"""
FAQ-Only Widget: lightweight widget variant without LLM.
Shows a searchable FAQ directory directly in the chat bubble.
"""
(function () {
  const script = document.currentScript;
  const widgetKey = script.getAttribute("data-widget-key");
  const apiUrl = script.getAttribute("data-api-url") || window.location.origin;

  if (!widgetKey) { console.error("FAQ Widget: data-widget-key required"); return; }

  const PRIMARY = "#2563eb";
  const style = document.createElement("style");
  style.textContent = `
    #faq-root * { box-sizing: border-box; margin: 0; padding: 0; }
    #faq-root { position: fixed; bottom: 20px; right: 20px; z-index: 99999; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    .faq-bubble { width: 56px; height: 56px; border-radius: 50%; background: ${PRIMARY}; color: #fff; border: none; cursor: pointer; display: flex; align-items: center; justify-content: center; font-size: 24px; box-shadow: 0 4px 16px rgba(0,0,0,0.2); }
    .faq-panel { display: none; position: absolute; bottom: 68px; right: 0; width: 360px; max-height: 480px; background: #fff; border-radius: 14px; box-shadow: 0 8px 32px rgba(0,0,0,0.15); flex-direction: column; overflow: hidden; }
    .faq-panel.open { display: flex; }
    .faq-header { background: ${PRIMARY}; color: #fff; padding: 14px 16px; font-weight: 600; font-size: 14px; }
    .faq-search { padding: 10px 14px; border-bottom: 1px solid #e2e8f0; }
    .faq-search input { width: 100%; padding: 8px 12px; border: 1px solid #e2e8f0; border-radius: 8px; font-size: 13px; outline: none; }
    .faq-search input:focus { border-color: ${PRIMARY}; }
    .faq-list { flex: 1; overflow-y: auto; padding: 8px 0; }
    .faq-item { padding: 10px 16px; cursor: pointer; font-size: 13px; border-bottom: 1px solid #f1f5f9; display: flex; align-items: center; gap: 8px; }
    .faq-item:hover { background: #f8fafc; }
    .faq-item .faq-q { flex: 1; }
    .faq-item .faq-arrow { color: #94a3b8; }
    .faq-answer { padding: 14px 16px; font-size: 13px; line-height: 1.5; border-bottom: 1px solid #e2e8f0; display: none; }
    .faq-answer.show { display: block; }
    .faq-back { font-size: 12px; color: ${PRIMARY}; cursor: pointer; margin-bottom: 8px; display: inline-block; }
    .faq-footer { padding: 8px 14px; font-size: 11px; color: #94a3b8; text-align: center; border-top: 1px solid #e2e8f0; }
    @media (max-width: 480px) { .faq-panel { width: 100vw; height: 70vh; position: fixed; bottom: 0; right: 0; left: 0; border-radius: 14px 14px 0 0; } }
  `;
  document.head.appendChild(style);

  const root = document.createElement("div");
  root.id = "faq-root";
  root.innerHTML = `
    <div class="faq-panel" id="faq-panel">
      <div class="faq-header">❓ Foire aux questions</div>
      <div class="faq-search"><input type="text" id="faq-search" placeholder="Rechercher une question..."></div>
      <div class="faq-list" id="faq-list"></div>
      <div class="faq-footer">Propulsé par Facilitateur</div>
    </div>
    <button class="faq-bubble" id="faq-toggle">❓</button>
  `;
  document.body.appendChild(root);

  let faqData = [];

  async function loadFAQ() {
    try {
      const resp = await fetch(apiUrl + "/api/v1/chat/faq?widget_key=" + widgetKey);
      if (resp.ok) {
        faqData = await resp.json();
      } else {
        faqData = [];
      }
    } catch(e) {
      // Use demo data if API unavailable
      faqData = [
        { q: "Comment créer un compte ?", a: "Cliquez sur S'inscrire en haut à droite et remplissez le formulaire." },
        { q: "Comment réinitialiser mon mot de passe ?", a: "Cliquez sur 'Mot de passe oublié' sur la page de connexion." },
        { q: "Quels sont les moyens de paiement ?", a: "Nous acceptons les cartes bancaires, PayPal et les virements." },
        { q: "Comment suivre ma commande ?", a: "Connectez-vous à votre compte et allez dans 'Mes commandes'." },
        { q: "Délai de livraison ?", a: "Livraison en 3-5 jours ouvrés. Express en 24-48h." },
      ];
    }
    renderFAQ(faqData);
  }

  function renderFAQ(items) {
    const listEl = document.getElementById("faq-list");
    listEl.innerHTML = items.map((item, i) => `
      <div class="faq-item" onclick="document.querySelectorAll('.faq-answer')[${i}].classList.toggle('show')">
        <span class="faq-q">${item.q}</span>
        <span class="faq-arrow">▾</span>
      </div>
      <div class="faq-answer">
        <span class="faq-back" onclick="event.stopPropagation();document.querySelectorAll('.faq-answer')[${i}].classList.remove('show')">← Retour</span>
        <div>${item.a}</div>
      </div>
    `).join('');
  }

  document.getElementById("faq-toggle").addEventListener("click", () => {
    document.getElementById("faq-panel").classList.toggle("open");
  });

  document.getElementById("faq-search").addEventListener("input", (e) => {
    const q = e.target.value.toLowerCase().trim();
    renderFAQ(q ? faqData.filter(f => f.q.toLowerCase().includes(q) || f.a.toLowerCase().includes(q)) : faqData);
  });

  loadFAQ();
})();
