"use strict";
// Item stats without opening the item: a card beside the pointer (or keyboard focus) on the desktop, and a sheet over
// the page on touch screens. Any link to #items/<id> or element with data-item-id gets it by itself.
(() => {
    const SELECTOR = 'a[href^="#items/"],[data-item-id]', DELAY = 120, GAP = 12;
    let card, sheet, anchor, timer, lastPointer = "mouse", passClick = false;

    function itemOf(node) {
        const host = node instanceof Element && !node.closest(".item-peek") ? node.closest(SELECTOR) : null;
        const id = Number(host?.dataset.itemId ?? host?.getAttribute("href").slice(7));
        return host && Number.isInteger(id) && (items.has(id) || packItems().has(id)) ? {host, id} : null;
    }
    // What changes when the item replaces the worn one: points first, then every stat that differs. Enchants stay out,
    // as in the upgrade lists, so a new item is not punished for being unenchanted.
    function comparison(box, id, suffix) {
        const row = current(), gear = row?.equipment ?? row?.lastKnownEquipment, weights = gearWeights(), raw = items.get(id)?.raw;
        if (!gear || !weights || !canScore(id, suffix)) return;
        const own = gearModel.slotsFor(raw, row)[0];
        const score = element(box, "p", "", "item-worth");
        element(score, "strong", statScore(itemStats(id, suffix, null, own), weights).toFixed(1) + " points");
        score.append(" · " + weights.name);
        if (gear.some(e => e.itemID === id && (e.suffixID || 0) === (suffix || 0))) { score.append(" · equipped"); return; }
        // Also items for a later level: the tooltip already shows the level they need.
        const later = {...row, level: 60};
        if (!canWear(raw, later)) { element(box, "small", "Your class cannot use this item.", "loss"); return; }
        const best = itemSlotGains(id, raw, gear, weights, suffix, later).sort((a, b) => b.gain - a.gain)[0];
        if (!best) return;
        const replaced = gear.filter(e => e.slot === best.slot || (best.slot === 16 && raw.handType === 4 && e.slot === 17));
        const vs = element(box, "div", "", "peek-compare");
        const head = element(vs, "p", "", "peek-versus");
        element(head, "strong", pointsText(best.gain) + " points", best.gain > 0.05 ? "gain" : best.gain < -0.05 ? "loss" : "muted");
        head.append(replaced.length ? " if it replaces " : " in an empty slot");
        replaced.forEach((e, i) => { if (i) head.append(" and "); element(head, "span", itemTitle(e.itemID), "quality-" + itemQuality(e.itemID)); });
        if (!replaced.length) return; // the tooltip above already lists everything that is new
        const change = {...itemStats(id, suffix, null, best.slot)};
        for (const e of replaced) for (const [k, n] of Object.entries(itemStats(e.itemID, e.suffixID, null, e.slot))) change[k] = (change[k] ?? 0) - n;
        const list = element(vs, "ul");
        for (const [k, n] of Object.entries(change)) {
            const amount = Math.round(n * 10) / 10;
            if (amount) element(list, "li", (amount > 0 ? "+" : "−") + Math.abs(amount) + " " + statName(k), amount > 0 ? "gain" : "loss");
        }
    }
    function fill(box, {host, id}) {
        const slot = Number(host.dataset.slot), row = current();
        const worn = slot ? (row?.equipment ?? row?.lastKnownEquipment)?.find(e => e.slot === slot && e.itemID === id) : null;
        const suffix = Number(host.dataset.suffix) || null;
        const {raw, card} = itemTooltip(box, id, {observed: worn ?? (suffix ? {itemID: id, suffixID: suffix} : undefined)});
        const own = (row?.equipment ?? row?.lastKnownEquipment)?.find(e => e.itemID === id);
        comparison(box, id, suffix ?? worn?.suffixID ?? own?.suffixID);
        for (const r of acquisitionRoutes(raw, card).slice(0, 2)) {
            const line = element(box, "p", "", "peek-route");
            element(line, "span", routeName({category: r.kind, zone: r.text}), "chip");
            line.append(" " + (r.text || ""));
        }
    }
    function hide() {
        clearTimeout(timer);
        anchor?.removeAttribute("aria-describedby");
        anchor = null;
        if (card) card.hidden = true;
    }
    function show(target) {
        if (!target.host.isConnected) return;
        if (!card) {
            card = element(document.body, "div", "", "item-peek");
            card.id = "item-peek"; card.setAttribute("role", "tooltip");
        }
        card.replaceChildren();
        fill(card, target);
        card.hidden = false;
        target.host.setAttribute("aria-describedby", card.id);
        place();
    }
    function place() {
        // Beside the item, on the side with room, and always whole on the screen.
        const at = anchor.getBoundingClientRect(), w = card.offsetWidth, h = card.offsetHeight;
        const right = at.right + GAP + w <= innerWidth, left = at.left - GAP - w >= 0;
        const x = right ? at.right + GAP : left ? at.left - GAP - w : Math.min(Math.max(GAP, at.left), innerWidth - w - GAP);
        let y = Math.min(at.top, innerHeight - h - GAP);
        if (!right && !left) y = at.bottom + GAP + h <= innerHeight ? at.bottom + GAP : at.top - GAP - h;
        card.style.left = Math.max(GAP, x) + "px";
        card.style.top = Math.max(GAP, y) + "px";
    }
    function aim(node, delay) {
        const target = itemOf(node);
        if (target?.host === anchor) return;
        hide();
        if (!target) return;
        anchor = target.host;
        timer = setTimeout(() => show(target), delay);
    }
    function openSheet(target) {
        hide();
        if (!sheet) {
            sheet = element(document.body, "dialog", "", "item-peek item-sheet");
            sheet.setAttribute("aria-label", "Item");
            sheet.addEventListener("click", e => { if (e.target === sheet) sheet.close(); });
        }
        sheet.replaceChildren();
        const body = element(sheet, "div", "", "item-sheet-body");
        fill(body, target);
        const bar = element(sheet, "div", "", "action-row");
        const more = element(bar, "button", "All details", "secondary"), close = element(bar, "button", "Close", "primary");
        more.type = close.type = "button";
        // The tap does what a click on the item does on the desktop.
        more.onclick = () => {
            sheet.close();
            if (target.host.tagName === "A") location.hash = target.host.getAttribute("href");
            else if (target.host.tagName === "BUTTON") { passClick = true; target.host.click(); passClick = false; }
            else location.hash = "#items/" + target.id;
        };
        close.onclick = () => sheet.close();
        sheet.showModal();
        close.focus({preventScroll: true});
        body.scrollTop = 0;
    }

    document.addEventListener("pointerdown", e => { lastPointer = e.pointerType; }, true);
    document.addEventListener("keydown", e => { lastPointer = "key"; if (e.key === "Escape") hide(); }, true);
    const hovers = e => e.pointerType === "mouse" || e.pointerType === "pen";
    // While the keyboard moves the focus the page scrolls under a still mouse, which also fires pointerover: only a
    // mouse that really moves takes over again.
    document.addEventListener("pointerover", e => { if (hovers(e) && lastPointer !== "key") aim(e.target, DELAY); });
    document.addEventListener("pointermove", e => {
        if (lastPointer !== "key" || !hovers(e) || !(e.movementX || e.movementY)) return;
        lastPointer = e.pointerType;
        aim(e.target, DELAY);
    });
    document.documentElement.addEventListener("pointerleave", hide);
    document.addEventListener("focusin", e => { if (lastPointer === "key") aim(e.target, 0); });
    document.addEventListener("focusout", hide);
    document.addEventListener("click", e => {
        if (passClick || lastPointer !== "touch") { hide(); return; }
        const target = itemOf(e.target);
        if (!target) return;
        e.preventDefault();
        e.stopPropagation();
        openSheet(target);
    }, true);
    // Moving the focus scrolls the page: then the card follows. With a mouse the item has left the pointer.
    window.addEventListener("scroll", () => {
        if (lastPointer !== "key") hide(); else if (anchor?.isConnected && card && !card.hidden) place();
    }, {passive: true, capture: true});
    window.addEventListener("hashchange", () => { hide(); if (sheet?.open) sheet.close(); });
})();
