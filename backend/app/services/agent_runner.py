"""AI Agent Runner — orchestrates tool-calling loop with LLM.

Flow:
  1. User message received
  2. Agent checks if KB search needed
  3. Agent decides which tools to call
  4. Tools execute → results fed back to LLM
  5. LLM generates final response
  6. Agent detects if human handoff needed
"""

import json
from app.services.llm_provider import get_llm_provider
from app.services.agent_tools import AgentToolkit, Tool
from app.core.config import get_settings

settings = get_settings()


async def run_agent(
    user_message: str,
    agent_config: dict,
    conversation_history: list[dict],  # [{"role": "user/assistant", "content": "..."}]
    org_id: str,
    department_id: str = "",
    language: str = "fr",
    visitor_email: str = "",
) -> dict:
    """Run the AI agent: KB search → tool calls → response."""

    persona = agent_config.get("persona", "Tu es un assistant clientèle professionnel et utile.")
    tool_names = agent_config.get("tools", ["search_knowledge_base", "transfer_to_human"])
    tools = AgentToolkit.get_tools_for_agent(tool_names)
    llm = get_llm_provider()

    # Step 1: RAG search (always, for grounding)
    from app.services.rag_service import search_knowledge
    kb_sources = await search_knowledge(
        org_id, user_message, language,
        department_id=department_id or None,
    )

    # Step 2: Build context
    context_parts = [f"# Contexte KB:\n" + "\n---\n".join([s["text"] for s in kb_sources[:3]])] if kb_sources else []

    # Step 3: Tool calling prompt
    tool_descriptions = "\n".join([
        f"- **{t.name}**: {t.description}\n  Paramètres: {json.dumps(t.parameters, ensure_ascii=False)}"
        for t in tools
    ])

    system_prompt = f"""{persona}

Tu travailles pour l'organisation et tu réponds en {language}.

## Règles
1. Sois concis, poli, et professionnel.
2. Utilise le contexte KB quand il est pertinent.
3. Si tu as besoin d'une action (créer un ticket, vérifier une commande, calculer), utilise les outils disponibles.
4. Si la question dépasse tes capacités, propose un transfert à un agent humain.
5. Ne mens pas. Si tu ne sais pas, dis-le.

## Outils disponibles
{tool_descriptions}

## Format de réponse
Réponds TOUJOURS au format JSON:

Si tu veux juste répondre:
{{"action": "reply", "content": "Ta réponse ici"}}

Si tu veux appeler un outil:
{{"action": "tool_call", "tool": "nom_de_l_outil", "arguments": {{"param1": "valeur1"}}}}

{chr(10).join(context_parts)}"""

    # Build conversation with tool-calling loop (max 3 tool calls)
    messages = [{"role": "system", "content": system_prompt}]
    for h in conversation_history[-10:]:  # Last 10 messages for context
        messages.append(h)
    messages.append({"role": "user", "content": user_message})

    tool_results = []
    max_iterations = 3

    for iteration in range(max_iterations):
        # Generate (use LLM with structured output prompt)
        raw_response = await llm.generate(
            system_prompt=system_prompt,
            user_message=user_message if iteration == 0 else f"[Résultat de l'outil]: {json.dumps(tool_results, ensure_ascii=False)}\n\nQue réponds-tu au visiteur ?",
            max_tokens=800,
            temperature=0.3,
        )

        # Parse JSON response
        try:
            parsed = json.loads(raw_response.strip().removeprefix("```json").removesuffix("```").strip())
        except json.JSONDecodeError:
            # Fallback: treat as plain reply
            return {
                "action": "reply",
                "content": raw_response,
                "sources": [{"text": s["text"][:200], "doc_id": s["doc_id"]} for s in kb_sources],
                "tool_calls": tool_results,
            }

        if parsed.get("action") == "reply":
            return {
                "action": "reply",
                "content": parsed.get("content", raw_response),
                "sources": [{"text": s["text"][:200], "doc_id": s["doc_id"]} for s in kb_sources],
                "tool_calls": tool_results,
            }

        elif parsed.get("action") == "tool_call":
            tool_name = parsed.get("tool")
            tool_args = parsed.get("arguments", {})
            tool = AgentToolkit.get(tool_name)

            if not tool:
                tool_results.append({"tool": tool_name, "error": "Outil non trouvé"})
                continue

            # Inject org_id and other context
            tool_args["org_id"] = org_id
            if department_id:
                tool_args["department_id"] = department_id
            tool_args["language"] = language
            if visitor_email:
                tool_args.setdefault("email", visitor_email)

            # Execute tool
            try:
                result = await tool.handler(**tool_args)
                tool_results.append({"tool": tool_name, "result": result})
            except Exception as e:
                tool_results.append({"tool": tool_name, "error": str(e)})

            # If transfer to human, stop
            if tool_name == "transfer_to_human":
                return {
                    "action": "transfer",
                    "content": "Je vous transfère à un agent humain.",
                    "sources": [],
                    "tool_calls": tool_results,
                    "transfer_reason": tool_args.get("reason", ""),
                }

    # Max iterations reached — generate final response
    return {
        "action": "reply",
        "content": "Je n'ai pas pu traiter votre demande complètement. Un agent humain va prendre le relais.",
        "sources": [],
        "tool_calls": tool_results,
        "needs_human": True,
    }
