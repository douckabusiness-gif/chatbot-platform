/**
 * Chatbot Platform - Widget Embed v2
 * Chargement dynamique de la config depuis le serveur.
 *
 * Usage: <script src="http://your-domain/widget/chat-widget.js"
 *          data-widget-key="YOUR_KEY" data-api-url="http://your-domain"></script>
 */
(function () {
  const script = document.currentScript;
  const widgetKey = script.getAttribute("data-widget-key");
  const apiUrl = script.getAttribute("data-api-url") || window.location.origin;

  if (!widgetKey) {
    console.error("Chat Widget: data-widget-key required");
    return;
  }

  // Persistent visitor identity
  let visitorId = localStorage.getItem("cw_visitor_id");
  if (!visitorId) {
    visitorId = "v_" + Math.random().toString(36).substring(2, 15) + Date.now().toString(36);
    localStorage.setItem("cw_visitor_id", visitorId);
  }

  let visitorName = localStorage.getItem("cw_visitor_name") || "Visiteur";
  let conversationId = sessionStorage.getItem("cw_conv_id") || null;
  let widgetConfig = null;

  // Fetch config from server
  async function loadConfig() {
    try {
      const resp = await fetch(apiUrl + "/api/v1/widget-api/config/" + widgetKey);
      if (resp.ok) {
        widgetConfig = await resp.json();
      }
    } catch (e) {
      console.warn("Widget: unable to load config, using defaults");
    }

    if (!widgetConfig) {
      widgetConfig = {
        widget_key: widgetKey,
        name: "Support",
        settings: {
          greeting: "Bonjour ! Comment puis-je vous aider ?",
          color: "#2563eb",
          position: "bottom-right",
          agent_name: "Support",
          languages: ["fr"],
        },
      };
    }
    return widgetConfig;
  }

  // Inject dynamic CSS
  function injectStyles(color, position) {
    const pos = position === "bottom-left" ? "left: 20px; right: auto;" : "right: 20px; left: auto;";
    const style = document.createElement("style");
    style.textContent = `
      #cw-root * { box-sizing: border-box; margin: 0; padding: 0; }
      #cw-root {
        position: fixed; bottom: 20px; ${pos} z-index: 99999;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
      }
      .cw-bubble {
        width: 60px; height: 60px; border-radius: 50%;
        background: ${color}; color: #fff; border: none; cursor: pointer;
        display: flex; align-items: center; justify-content: center;
        font-size: 26px; box-shadow: 0 4px 16px rgba(0,0,0,0.25);
        transition: transform 0.2s, box-shadow 0.2s;
        position: relative;
      }
      .cw-bubble:hover { transform: scale(1.08); box-shadow: 0 6px 20px rgba(0,0,0,0.3); }
      .cw-bubble .cw-unread {
        position: absolute; top: -2px; right: -2px; width: 18px; height: 18px;
        background: #ef4444; border-radius: 50%; font-size: 11px;
        display: none; align-items: center; justify-content: center; color: #fff; font-weight: bold;
      }
      .cw-panel {
        display: none; position: absolute; bottom: 75px; ${pos}
        width: 380px; height: 520px; background: #fff; border-radius: 16px;
        box-shadow: 0 8px 32px rgba(0,0,0,0.18); flex-direction: column;
        overflow: hidden; animation: cw-slide-up 0.25s ease-out;
      }
      @keyframes cw-slide-up {
        from { opacity: 0; transform: translateY(12px); }
        to { opacity: 1; transform: translateY(0); }
      }
      .cw-panel.open { display: flex; }
      .cw-header {
        background: ${color}; color: #fff; padding: 14px 18px;
        font-weight: 600; font-size: 14px; display: flex; align-items: center; gap: 10px;
      }
      .cw-header .cw-logo { width: 32px; height: 32px; border-radius: 50%; background: rgba(255,255,255,0.2); display: flex; align-items: center; justify-content: center; font-size: 18px; }
      .cw-header .cw-close { margin-left: auto; cursor: pointer; opacity: 0.7; font-size: 20px; }
      .cw-header .cw-close:hover { opacity: 1; }
      .cw-messages {
        flex: 1; overflow-y: auto; padding: 14px;
        display: flex; flex-direction: column; gap: 8px; background: #f8fafc;
      }
      .cw-msg {
        max-width: 82%; padding: 10px 14px; border-radius: 14px;
        font-size: 13.5px; line-height: 1.45; word-break: break-word; position: relative;
      }
      .cw-msg.bot { background: #fff; align-self: flex-start; border: 1px solid #e2e8f0; border-bottom-left-radius: 4px; }
      .cw-msg.visitor { background: ${color}; color: #fff; align-self: flex-end; border-bottom-right-radius: 4px; }
      .cw-msg .cw-time { font-size: 10px; opacity: 0.6; margin-top: 4px; text-align: right; }
      .cw-msg.bot .cw-time { text-align: left; }
      .cw-sources { font-size: 10px; color: #94a3b8; margin-top: 4px; font-style: italic; }
      .cw-input-area {
        display: flex; padding: 10px 12px; border-top: 1px solid #e2e8f0; background: #fff; gap: 8px;
      }
      .cw-input {
        flex: 1; padding: 10px 14px; border: 1px solid #e2e8f0; border-radius: 24px;
        font-size: 13.5px; outline: none; transition: border-color 0.15s;
      }
      .cw-input:focus { border-color: ${color}; }
      .cw-send {
        background: ${color}; color: #fff; border: none; width: 40px; height: 40px;
        border-radius: 50%; cursor: pointer; font-size: 16px; flex-shrink: 0;
        transition: opacity 0.15s;
      }
      .cw-send:disabled { opacity: 0.5; cursor: default; }
      .cw-mic {
        background: none; color: #64748b; border: none; width: 36px; height: 36px;
        border-radius: 50%; cursor: pointer; font-size: 18px; flex-shrink: 0;
        transition: all 0.15s; display: flex; align-items: center; justify-content: center;
      }
      .cw-mic:hover { color: ${color}; }
      .cw-mic.recording { color: #ef4444; animation: cw-pulse 1.2s infinite; }
      @keyframes cw-pulse { 0%,100% { transform: scale(1); } 50% { transform: scale(1.2); } }
      .cw-typing {
        display: flex; gap: 4px; padding: 10px 14px; align-self: flex-start;
      }
      .cw-typing span {
        width: 7px; height: 7px; background: #94a3b8; border-radius: 50%;
        animation: cw-bounce 1.2s infinite;
      }
      .cw-typing span:nth-child(2) { animation-delay: 0.15s; }
      .cw-typing span:nth-child(3) { animation-delay: 0.3s; }
      @keyframes cw-bounce { 0%,60%,100% { transform: translateY(0); } 30% { transform: translateY(-6px); } }
      .cw-system { text-align: center; font-size: 12px; color: #94a3b8; padding: 6px; }
      @media (max-width: 480px) {
        .cw-panel { width: 100vw; height: 100vh; position: fixed; bottom: 0; right: 0; left: 0; border-radius: 0; }
      }
    `;
    document.head.appendChild(style);
  }

  // Build DOM
  function buildUI() {
    const cfg = widgetConfig.settings;
    const container = document.createElement("div");
    container.id = "cw-root";
    container.innerHTML = `
      <div class="cw-panel" id="cw-panel">
        <div class="cw-header">
          <div class="cw-logo">${cfg.logo ? '<img src="' + cfg.logo + '" style="width:100%;height:100%;border-radius:50%;object-fit:cover;">' : '💬'}</div>
          <div>${widgetConfig.name}</div>
          <div class="cw-close" id="cw-close">✕</div>
        </div>
        <div class="cw-messages" id="cw-messages">
          <div class="cw-msg bot">
            ${cfg.greeting}
            <div class="cw-time">${new Date().toLocaleTimeString([], {hour:'2-digit',minute:'2-digit'})}</div>
          </div>
        </div>
        <div class="cw-input-area">
          <button class="cw-mic" id="cw-mic" title="Enregistrer un message vocal">🎤</button>
          <input class="cw-input" id="cw-input" placeholder="Écrivez votre message..." />
          <button class="cw-send" id="cw-send">➤</button>
        </div>
      </div>
      <button class="cw-bubble" id="cw-toggle">
        💬
        <div class="cw-unread" id="cw-unread">1</div>
      </button>
    `;
    document.body.appendChild(container);

    // DOM refs
    const panel = document.getElementById("cw-panel");
    const toggle = document.getElementById("cw-toggle");
    const close = document.getElementById("cw-close");
    const messagesEl = document.getElementById("cw-messages");
    const inputEl = document.getElementById("cw-input");
    const sendEl = document.getElementById("cw-send");

    // Toggle
    toggle.addEventListener("click", () => {
      panel.classList.toggle("open");
      if (panel.classList.contains("open")) {
        document.getElementById("cw-unread").style.display = "none";
        inputEl.focus();
      }
    });

    close.addEventListener("click", () => panel.classList.remove("open"));

    // Send message
    async function sendMessage() {
      const text = inputEl.value.trim();
      if (!text) return;

      // Persistent name capture
      if (!localStorage.getItem("cw_visitor_name") && visitorName === "Visiteur" && text.includes("je m'appelle")) {
        const nameMatch = text.match(/je m'appelle\s+(\w+)|je suis\s+(\w+)|mon nom est\s+(\w+)/i);
        if (nameMatch) {
          visitorName = nameMatch[1] || nameMatch[2] || nameMatch[3];
          localStorage.setItem("cw_visitor_name", visitorName);
        }
      }

      addMessage("visitor", text);
      inputEl.value = "";
      sendEl.disabled = true;

      // Typing indicator
      const typingEl = document.createElement("div");
      typingEl.className = "cw-typing";
      typingEl.innerHTML = "<span></span><span></span><span></span>";
      messagesEl.appendChild(typingEl);
      scrollBottom();

      try {
        const resp = await fetch(apiUrl + "/api/v1/chat/send", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            widget_key: widgetKey,
            visitor_id: visitorId,
            visitor_name: visitorName,
            message: text,
            language: cfg.languages ? cfg.languages[0] : "fr",
            conversation_id: conversationId,
          }),
        });

        const data = await resp.json();
        conversationId = data.conversation_id;
        sessionStorage.setItem("cw_conv_id", conversationId);
        typingEl.remove();

        addMessage("bot", data.reply, data.sources);

        // If handoff happened
        if (data.status === "waiting_human" || data.status === "with_human") {
          addSystemMessage("🔔 Un agent va prendre le relais.");
        }
      } catch (err) {
        typingEl.remove();
        addMessage("bot", "Désolé, une erreur est survenue. Veuillez réessayer.");
      } finally {
        sendEl.disabled = false;
        inputEl.focus();
      }
    }

    function addMessage(type, content, sources) {
      const msg = document.createElement("div");
      msg.className = "cw-msg " + type;
      const time = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
      msg.innerHTML = content + '<div class="cw-time">' + time + "</div>";
      if (sources && sources.length) {
        const src = document.createElement("div");
        src.className = "cw-sources";
        src.textContent = "📎 Sources: " + sources.map(s => s.doc_id?.substring(0, 6)).join(", ");
        msg.appendChild(src);
      }
      messagesEl.appendChild(msg);
      scrollBottom();
    }

    function addSystemMessage(text) {
      const el = document.createElement("div");
      el.className = "cw-system";
      el.textContent = text;
      messagesEl.appendChild(el);
      scrollBottom();
    }

    function scrollBottom() {
      messagesEl.scrollTop = messagesEl.scrollHeight;
    }

    sendEl.addEventListener("click", sendMessage);
    inputEl.addEventListener("keydown", (e) => {
      if (e.key === "Enter" && !e.shiftKey) {
        e.preventDefault();
        sendMessage();
      }
    });

    // Voice recording
    const micEl = document.getElementById("cw-mic");
    let mediaRecorder = null;
    let audioChunks = [];
    let isRecording = false;

    micEl.addEventListener("click", async () => {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        addMessage("bot", "L'enregistrement vocal n'est pas supporté sur ce navigateur.");
        return;
      }

      if (isRecording) {
        // Stop recording
        mediaRecorder.stop();
        micEl.classList.remove("recording");
        micEl.textContent = "🎤";
        isRecording = false;
        return;
      }

      // Start recording
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaRecorder = new MediaRecorder(stream, { mimeType: "audio/webm" });
        audioChunks = [];

        mediaRecorder.ondataavailable = (e) => {
          if (e.data.size > 0) audioChunks.push(e.data);
        };

        mediaRecorder.onstop = async () => {
          stream.getTracks().forEach(t => t.stop());
          const audioBlob = new Blob(audioChunks, { type: "audio/webm" });
          await processVoiceMessage(audioBlob);
        };

        mediaRecorder.start();
        micEl.classList.add("recording");
        micEl.textContent = "⏹";
        isRecording = true;

        // Auto-stop after 30 seconds
        setTimeout(() => {
          if (isRecording && mediaRecorder.state === "recording") {
            mediaRecorder.stop();
            micEl.classList.remove("recording");
            micEl.textContent = "🎤";
            isRecording = false;
          }
        }, 30000);
      } catch (err) {
        addMessage("bot", "Impossible d'accéder au microphone. Vérifiez les permissions.");
      }
    });

    async function processVoiceMessage(audioBlob) {
      addMessage("visitor", "🎙️ Enregistrement vocal...");

      const formData = new FormData();
      formData.append("file", audioBlob, "voice.webm");
      formData.append("widget_key", widgetKey);
      formData.append("visitor_id", visitorId);
      formData.append("language", cfg.languages ? cfg.languages[0] : "fr");
      if (conversationId) formData.append("conversation_id", conversationId);

      const typingEl = document.createElement("div");
      typingEl.className = "cw-typing";
      typingEl.innerHTML = "<span></span><span></span><span></span>";
      messagesEl.appendChild(typingEl);
      scrollBottom();

      try {
        const resp = await fetch(apiUrl + "/api/v1/voice/chat-voice", {
          method: "POST",
          body: formData,
        });

        const data = await resp.json();
        conversationId = data.conversation_id;
        sessionStorage.setItem("cw_conv_id", conversationId);

        typingEl.remove();

        // Show transcript
        const lastMsg = messagesEl.querySelector(".cw-msg.visitor:last-child");
        if (lastMsg) lastMsg.textContent = "🎙️ " + data.transcript;

        // Show reply
        addMessage("bot", data.reply, data.sources);

        // Play audio response
        if (data.audio) {
          const audio = new Audio(data.audio);
          audio.play().catch(() => {});
        }
      } catch (err) {
        typingEl.remove();
        addMessage("bot", "Désolé, une erreur est survenue avec le message vocal.");
      }
    }

    // Expose API
    window.ChatWidget = {
      open: () => panel.classList.add("open"),
      close: () => panel.classList.remove("open"),
      send: (text) => {
        inputEl.value = text;
        sendMessage();
      },
    };
  }

  // Bootstrap
  (async function init() {
    await loadConfig();
    injectStyles(
      widgetConfig.settings.color || "#2563eb",
      widgetConfig.settings.position || "bottom-right"
    );
    buildUI();
  })();
})();
