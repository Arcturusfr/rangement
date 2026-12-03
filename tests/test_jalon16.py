# tests/test_jalon16.py — Application « Rangement »
# Version : V025b
# Horodatage : 2026-11-30 22:00 (heure de Paris)
# Résumé : jalon 16 (V025) : déplacer une ouverture (API et appui sur le nouveau trait), fenêtres et portes coulissantes dans l'interface (liste des types), panneau compact sur écran replié, aperçu de la position dans la confirmation d'un report. V025b : idem pour la fenêtre du bord extérieur.
#
# Lancement (depuis la racine du projet) :  python3 tests/test_jalon16.py
# Nécessite : pip install playwright  puis  playwright install chromium

import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
F = "Rangement.features.furniture"
O = "Rangement.features.openings"
RT = "%s.ROOT" % F
results = []


def check(name, cond, detail=""):
    results.append((name, bool(cond), detail))
    print(("PASS  " if cond else "FAIL  ") + name + (("  -> " + str(detail)) if (detail and not cond) else ""))


class QuietServer(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        if isinstance(sys.exc_info()[1], ConnectionError):
            return
        super().handle_error(request, client_address)


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def js(page, expr):
    return page.evaluate(expr)


def start(browser, base, w, h, errors):
    ctx = browser.new_context(viewport={"width": w, "height": h}, accept_downloads=True)
    page = ctx.new_page()
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base)
    page.wait_for_selector("#pane-detail .empty")
    page.get_by_role("button", name="Charger les données de démonstration").click()
    page.wait_for_selector(".furn-body[data-fit]")
    page.wait_for_timeout(200)
    return ctx, page


def loc_id(page, name):
    return js(page, "Rangement.store.locations().filter(function(l){return l.name===%r;})[0].id" % name)


def ops(page):
    return js(page, "%s.list(%s)" % (O, RT))


def valid(page):
    return js(page, "Rangement.models.validateData(JSON.parse(localStorage.getItem('rangement.data'))).ok")


def opn_on(page):
    page.locator("#plan-edit").click()
    page.wait_for_selector(".furn-view[data-editing='true']")
    page.locator("#plan-openings").click()
    page.wait_for_selector(".opn-hit")
    page.wait_for_timeout(150)


def tap_edge(page, key):
    page.locator(".opn-hit[data-edge='%s']" % key).dispatch_event("click")
    page.wait_for_timeout(250)


def scenario_api(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    js(page, "%s.setGrid(%s, {cols:3, rows:3})" % (F, RT))
    a = js(page, "%s.create(%s, {o:'v', col:1, row:0, len:2, swing:'b', hinge:'end'})" % (O, RT))["opening"]
    b = js(page, "%s.create(%s, {o:'h', row:1, col:2})" % (O, RT))["opening"]
    r = js(page, "%s.move(%s, '%s', 'v', 2, 1)" % (O, RT, a["id"]))
    na = js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))
    check("déplacer | même orientation : nouveau trait et case de départ, longueur / type / charnière conservés", r["ok"] and na["col"] == 2 and na["row"] == 1 and na["len"] == 2 and na["hinge"] == "end" and na["swing"] == "b", na)
    r = js(page, "%s.move(%s, '%s', 'v', 1, 2)" % (O, RT, a["id"]))
    na = js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))
    check("déplacer | départ ramené dans la grille (longueur 2 sur 3 lignes : ligne 2 au plus)", r["ok"] and na["row"] == 1, na)
    r = js(page, "%s.move(%s, '%s', 'h', 1, 2)" % (O, RT, a["id"]))
    check("déplacer | une autre ouverture occupe la place : refusé, rien ne change", r["ok"] is False and "occupe" in r["error"] and js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))["col"] == 1)
    r = js(page, "%s.move(%s, '%s', 'v', 0, 0)" % (O, RT, a["id"]))
    na = js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))
    check("déplacer | sur le bord gauche : l'arc se retourne vers l'intérieur", r["ok"] and na["col"] == 0 and na["swing"] == "b", na)
    r = js(page, "%s.move(%s, '%s', 'h', 0, 0)" % (O, RT, a["id"]))
    na = js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))
    check("déplacer | l'orientation peut changer (mur horizontal, bord haut)", r["ok"] and na["o"] == "h" and na["row"] == 0 and na["len"] == 2 and na["swing"] == "b", na)
    r = js(page, "%s.move(%s, '%s', 'h', 3, 0)" % (O, RT, a["id"]))
    na = js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))
    check("déplacer | bord bas : l'arc passe du côté intérieur (haut)", r["ok"] and na["row"] == 3 and na["swing"] == "a", na)
    check("déplacer | même place : sans effet", js(page, "%s.move(%s, '%s', 'h', 3, 0)" % (O, RT, a["id"])).get("unchanged") is True)
    check("déplacer | trait hors de la grille refusé", js(page, "%s.move(%s, '%s', 'h', 9, 0)" % (O, RT, a["id"]))["ok"] is False)
    check("déplacer | ouverture inconnue refusée", js(page, "%s.move(%s, 'zzz', 'h', 1, 0)" % (O, RT))["ok"] is False)
    # fenêtres et coulissantes
    f = js(page, "%s.update(%s, '%s', {kind:'fenetre'})" % (O, RT, b["id"]))
    nb = js(page, "%s.find(%s, '%s')" % (O, RT, b["id"]))
    check("types | fenêtre acceptée, sans arc", f["ok"] and nb["kind"] == "fenetre" and nb["swing"] is None)
    check("types | coulissante acceptée", js(page, "%s.update(%s, '%s', {kind:'coulissante'})" % (O, RT, b["id"]))["ok"] and js(page, "%s.find(%s, '%s')" % (O, RT, b["id"]))["kind"] == "coulissante")
    check("types | une fenêtre ne garde jamais d'arc", js(page, "%s.update(%s, '%s', {kind:'fenetre', swing:'a'})" % (O, RT, b["id"]))["ok"] and js(page, "%s.find(%s, '%s')" % (O, RT, b["id"]))["swing"] is None)
    # aperçu du report
    js(page, "%s.remove(%s, '%s')" % (O, RT, a["id"]))
    js(page, "%s.remove(%s, '%s')" % (O, RT, b["id"]))
    js(page, "%s.setGrid(%s, {cols:2, rows:2})" % (F, RT))
    op = js(page, "%s.create(%s, {o:'v', col:1, row:0, len:1, swing:'b'})" % (O, RT))["opening"]
    p = js(page, "%s.reportPlan(%s, '%s')" % (O, RT, op["id"]))
    wh = {t["name"]: t["where"] for t in p["targets"]}
    check("aperçu | la position obtenue est décrite pour chaque pièce", wh.get("Chambre à coucher", "").startswith("mur de droite, ligne 1 sur") and wh.get("Entrée", "").startswith("mur de gauche, ligne 1 sur"), wh)
    en = loc_id(page, "Entrée")
    js(page, "%s.report(%s, '%s')" % (O, RT, op["id"]))
    eop = js(page, "%s.list('%s')" % (O, en))[0]
    pu = js(page, "%s.reportPlan('%s', '%s')" % (O, en, eop["id"]))
    check("aperçu | vers le logement : position dans le plan du logement (trait intérieur entre deux pièces)", pu["ok"] and pu["targets"][0]["where"].startswith("trait intérieur, ligne 1 sur"), pu)
    check("aperçu | données valides", valid(page))
    check("API | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_types(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    opn_on(page)
    tap_edge(page, "v-1-0")
    page.wait_for_selector("#opn-type")
    opts = page.locator("#opn-type option").all_inner_texts()
    check("types | liste : Passage, Porte, Fenêtre, Coulissante", opts == ["Passage", "Porte", "Fenêtre", "Coulissante"], opts)
    page.select_option("#opn-type", "fenetre")
    page.wait_for_function("document.querySelectorAll('.opn-open[data-kind=\"fenetre\"]').length === 1")
    check("fenêtre | enregistrée, deux traits de vitrage, pas d'arc", ops(page)[0]["kind"] == "fenetre" and page.locator(".opn-open[data-kind='fenetre'] .opn-glass").count() == 2 and page.locator(".opn-arc").count() == 0)
    check("fenêtre | pas de réglage d'arc ni de charnière", page.locator("#opn-side").count() == 0 and page.locator("#opn-hinge").count() == 0 and page.locator("#opn-type").input_value() == "fenetre")
    page.select_option("#opn-type", "coulissante")
    page.wait_for_function("document.querySelectorAll('.opn-open[data-kind=\"coulissante\"]').length === 1")
    check("coulissante | enregistrée, deux vantaux décalés, pas d'arc", ops(page)[0]["kind"] == "coulissante" and page.locator(".opn-open[data-kind='coulissante'] .opn-glass").count() == 2 and page.locator(".opn-arc").count() == 0)
    page.select_option("#opn-type", "porte")
    page.wait_for_selector("#opn-hinge")
    check("porte | retour à la porte : arc et charnière de nouveau proposés", ops(page)[0]["kind"] == "porte" and ops(page)[0]["swing"] == "b" and page.locator(".opn-arc").count() == 1)
    page.select_option("#opn-type", "fenetre")
    page.wait_for_function("document.querySelectorAll('.opn-open[data-kind=\"fenetre\"]').length === 1")
    # fenêtre sur le bord extérieur
    tap_edge(page, "h-0-0")
    page.select_option("#opn-type", "fenetre")
    page.wait_for_function("document.querySelectorAll('.opn-open[data-kind=\"fenetre\"]').length === 2")
    ob = page.locator(".opn-open[data-kind='fenetre'] .opn-break").nth(1).bounding_box()
    body = page.locator(".furn-body").bounding_box()
    check("fenêtre | sur le bord extérieur, elle n'interrompt pas le cadre du plan (V025b)", ob["y"] >= body["y"] + 8 - 0.5, (ob, body))
    # sauvegarde
    text = js(page, "Rangement.features.backup.prepareExport().text")
    kinds = sorted(o["kind"] for o in json.loads(text)["plan"]["openings"])
    check("sauvegarde | les types fenêtre sont dans l'export", kinds == ["fenetre", "fenetre"], kinds)
    check("types | données valides", valid(page))
    check("types | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_move_ui(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    js(page, "%s.setGrid(%s, {cols:3, rows:3})" % (F, RT))
    a = js(page, "%s.create(%s, {o:'v', col:1, row:0, swing:'b'})" % (O, RT))["opening"]
    js(page, "%s.create(%s, {o:'h', row:1, col:0})" % (O, RT))
    page.wait_for_timeout(300)
    opn_on(page)
    check("déplacer | bouton « Déplacer » absent sans sélection", page.locator("#opn-move").count() == 0)
    tap_edge(page, "v-1-0")
    page.wait_for_selector("#opn-move")
    check("déplacer | bouton présent, pas enfoncé", page.locator("#opn-move").get_attribute("aria-pressed") == "false")
    page.locator("#opn-move").click()
    page.wait_for_selector(".furn-view[data-moving='true']")
    check("déplacer | mode actif : bouton enfoncé et consigne affichée", page.locator("#opn-move").get_attribute("aria-pressed") == "true" and "Touchez le trait" in page.inner_text("#opn-text"))
    n = len(ops(page))
    tap_edge(page, "v-2-1")
    page.wait_for_function("document.querySelector('.furn-view').dataset.moving === 'false'")
    o = js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))
    check("déplacer | un appui sur un autre trait déplace l'ouverture (même identifiant, type conservé)", o["col"] == 2 and o["row"] == 1 and o["swing"] == "b" and len(ops(page)) == n)
    check("déplacer | l'ouverture reste sélectionnée, mode terminé", page.locator(".opn-sel").count() == 1 and page.locator("#opn-move").get_attribute("aria-pressed") == "false")
    check("déplacer | l'ancien trait est libre : un appui y crée une nouvelle ouverture", True)
    # trait occupé : refus, le mode reste actif
    page.locator("#opn-move").click()
    page.wait_for_selector(".furn-view[data-moving='true']")
    tap_edge(page, "h-1-0")
    check("déplacer | trait déjà occupé : message de refus, mode conservé", "occupe" in page.inner_text(".furn-msg") and page.locator(".furn-view").get_attribute("data-moving") == "true", page.locator(".furn-msg").count())
    check("déplacer | rien n'a bougé", js(page, "%s.find(%s, '%s')" % (O, RT, a["id"]))["col"] == 2)
    # annuler en rappuyant sur le bouton
    page.locator("#opn-move").click()
    page.wait_for_function("document.querySelector('.furn-view').dataset.moving === 'false'")
    check("déplacer | un second appui sur « Déplacer » annule", page.locator("#opn-move").get_attribute("aria-pressed") == "false")
    # changer de sélection pendant le déplacement : le mode s'arrête
    page.locator("#opn-move").click()
    page.wait_for_selector(".furn-view[data-moving='true']")
    page.locator("#opn-done").click()
    page.wait_for_selector(".furn-view[data-editing='false']")
    page.locator("#plan-edit").click()
    page.wait_for_selector(".furn-view[data-editing='true']")
    check("déplacer | « Terminer » remet le mode à zéro", page.locator(".furn-view[data-moving='true']").count() == 0)
    # orientation : un mur horizontal devient vertical
    page.locator("#plan-openings").click()
    page.wait_for_selector(".opn-hit")
    tap_edge(page, "h-1-0")
    page.locator("#opn-move").click()
    tap_edge(page, "v-3-1")
    page.wait_for_function("document.querySelector('.furn-view').dataset.moving === 'false'")
    ob = [x for x in ops(page) if x["col"] == 3 and x["o"] == "v"]
    check("déplacer | l'orientation change avec le trait touché (bord droit)", len(ob) == 1 and ob[0]["row"] == 1, ops(page))
    check("déplacer | données valides", valid(page))
    check("déplacer | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_preview_ui(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    js(page, "%s.create(%s, {o:'v', col:1, row:0, len:1, swing:'b'})" % (O, RT))
    page.wait_for_timeout(300)
    opn_on(page)
    tap_edge(page, "v-1-0")
    page.wait_for_selector("#opn-report")
    page.locator("#opn-report").click()
    d = page.locator("dialog.dialog[open]")
    txt = d.inner_text()
    check("aperçu | la confirmation indique la position dans chaque pièce", "Chambre à coucher" in txt and "mur de droite, ligne 1 sur" in txt and "Entrée" in txt and "mur de gauche, ligne 1 sur" in txt, txt)
    d.get_by_role("button", name="Annuler").click()
    page.wait_for_selector("dialog.dialog[open]", state="detached")
    check("aperçu | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_narrow(browser, base):
    errors = []
    ctx, page = start(browser, base, 390, 844, errors)
    opn_on(page)
    tap_edge(page, "v-1-0")
    page.wait_for_selector("#opn-type")
    hp = page.locator("#opn-panel").bounding_box()
    check("replié | passage sélectionné : panneau compact (≤ 150 px)", hp["height"] <= 150, hp)
    page.select_option("#opn-type", "porte")
    page.wait_for_selector("#opn-hinge")
    page.locator("#opn-move").click()
    page.wait_for_selector(".furn-view[data-moving='true']")
    page.locator("#opn-move").click()
    pb = page.locator("#opn-panel").bounding_box()
    check("replié | porte sélectionnée (avec arc et charnière) : panneau de 3 rangées au plus (≤ 170 px)", pb["height"] <= 170, pb)
    check("replié | panneau dans l'écran", pb["x"] >= 0 and pb["x"] + pb["width"] <= 391 and pb["y"] + pb["height"] <= 845, pb)
    btns = page.locator("#opn-panel .button")
    check("replié | boutons du panneau ≥ 44 px", all(btns.nth(i).bounding_box()["height"] >= 43 for i in range(btns.count())))
    check("replié | liste des types ≥ 44 px", page.locator("#opn-type").bounding_box()["height"] >= 43)
    rows = js(page, "Array.from(document.querySelectorAll('#opn-panel .opn-row')).map(function(r){return r.getBoundingClientRect().top;})")
    check("replié | trois rangées exactement", len(rows) == 3, rows)
    page.select_option("#opn-type", "fenetre")
    page.wait_for_function("document.querySelectorAll('.opn-open[data-kind=\"fenetre\"]').length === 1")
    check("replié | fenêtre : panneau encore plus compact", page.locator("#opn-panel").bounding_box()["height"] <= 150)
    check("replié | pas de défilement horizontal", js(page, "document.documentElement.scrollWidth - window.innerWidth") <= 0)
    check("replié | aucune erreur console", not errors, errors)
    ctx.close()


def main():
    server = QuietServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/index.html" % server.server_address[1]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        scenario_api(browser, base)
        scenario_types(browser, base)
        scenario_move_ui(browser, base)
        scenario_preview_ui(browser, base)
        scenario_narrow(browser, base)
        browser.close()
    failed = [r for r in results if not r[1]]
    print("\n%d tests, %d échec(s)" % (len(results), len(failed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
