# tests/test_jalon16bis.py — Application « Rangement »
# Version : V025c
# Horodatage : 2026-12-01 10:00 (heure de Paris)
# Résumé : correctifs V025a / V025b / V025c : cadre du logement jamais interrompu (aucune ouverture), cadre d'une pièce (murs) interrompu par toutes les ouvertures ; fenêtres et coulissantes centrées sur le côté de la case concernée (contre le cadre ou entre deux cases), cadre du plan jamais interrompu, lignes sans toucher les meubles ni le cadre dans un plan de pièce.
#
# Lancement (depuis la racine du projet) :  python3 tests/test_jalon16bis.py
# Nécessite : pip install playwright  puis  playwright install chromium

import functools
import http.server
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
    ctx = browser.new_context(viewport={"width": w, "height": h})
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


def glass(page, op_id):
    """Positions (x, y, largeur, hauteur) des lignes de vitrage d'une ouverture."""
    return js(page, """(function(){var g=document.querySelector('.opn-open[data-op="%s"]'); return Array.from(g.querySelectorAll('.opn-glass')).map(function(l){var r=l.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom];});})()""" % op_id)


def cell_rect(page, name):
    return js(page, "(function(){var c=Array.from(document.querySelectorAll('.furn-cell')).filter(function(e){return e.textContent.indexOf(%r)===0;})[0]; var r=c.getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom];})()" % name)


def scenario_plan(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    js(page, "%s.setGrid(%s, {cols:4, rows:4})" % (F, RT))
    ext = js(page, "%s.create(%s, {o:'h', row:0, col:0, kind:'fenetre'})" % (O, RT))["opening"]          # contre le cadre, sur la Chambre
    inn = js(page, "%s.create(%s, {o:'h', row:1, col:1, kind:'fenetre'})" % (O, RT))["opening"]          # sous l'Entrée, séparée du cadre
    sli = js(page, "%s.create(%s, {o:'h', row:1, col:2, kind:'coulissante'})" % (O, RT))["opening"]      # sous le Séjour
    page.wait_for_timeout(500)
    ch, en, sj = cell_rect(page, "Chambre"), cell_rect(page, "Entrée"), cell_rect(page, "Séjour")
    ge, gi, gs = glass(page, ext["id"]), glass(page, inn["id"]), glass(page, sli["id"])
    mid_e = (ge[0][1] + ge[1][3]) / 2
    mid_i = (gi[0][1] + gi[1][3]) / 2
    mid_s = (gs[0][1] + gs[1][3]) / 2
    check("plan | fenêtre contre le cadre : lignes centrées sur le côté haut de la case (± 1 px)", abs(mid_e - ch[1]) <= 1, (mid_e, ch[1]))
    check("plan | fenêtre séparée du cadre : lignes centrées sur le côté bas de la case (± 1 px)", abs(mid_i - en[3]) <= 1, (mid_i, en[3]))
    check("plan | coulissante : centrée de la même façon sur le côté bas de la case", abs(mid_s - sj[3]) <= 1, (mid_s, sj[3]))
    check("plan | écart entre les deux lignes identique contre le cadre et entre deux cases", abs((ge[1][1] - ge[0][1]) - (gi[1][1] - gi[0][1])) <= 0.5, (ge, gi))
    check("plan | le mur d'une pièce est coupé sous la fenêtre (dessin identique des deux côtés)", js(page, "document.querySelectorAll('.opn-open[data-kind=\"fenetre\"] .opn-break').length") == 2)
    # sur le bord gauche : case vide, centrée sur le bord de la grille
    lft = js(page, "%s.create(%s, {o:'v', col:0, row:1, len:2, kind:'fenetre'})" % (O, RT))["opening"]
    rgt = js(page, "%s.create(%s, {o:'v', col:4, row:1, len:2, kind:'fenetre'})" % (O, RT))["opening"]
    page.wait_for_timeout(400)
    gl, gr = glass(page, lft["id"]), glass(page, rgt["id"])
    body = js(page, "(function(){var g=document.querySelector('.furn-grid[data-zone=body]').getBoundingClientRect(); return [g.left,g.top,g.right,g.bottom];})()")
    check("plan | bords gauche et droit : lignes centrées sur le bord de la grille", abs((gl[0][0] + gl[1][2]) / 2 - body[0]) <= 1 and abs((gr[0][0] + gr[1][2]) / 2 - body[2]) <= 1, (gl, gr, body))
    body_box = page.locator(".furn-body").bounding_box()
    br_top = page.locator(".opn-open[data-op=\"%s\"] .opn-break" % ext["id"]).bounding_box()
    br_right = page.locator(".opn-open[data-op=\"%s\"] .opn-break" % rgt["id"]).bounding_box()
    check("plan | le cadre du plan n'est pas interrompu par une fenêtre (haut et droite)", br_top["y"] >= body_box["y"] + 8 - 0.5 and br_right["x"] + br_right["width"] <= body_box["x"] + body_box["width"] - 8 + 0.5, (br_top, br_right, body_box))
    check("plan | les ouvertures de type porte ne changent pas (coupure + arc)", js(page, "%s.create(%s, {o:'v', col:2, row:2, swing:'b'}).ok" % (O, RT)) is True)
    # aucune ouverture (passage, porte) n'interrompt le cadre du plan du logement
    pas = js(page, "%s.create(%s, {o:'h', row:4, col:0})" % (O, RT))["opening"]
    por = js(page, "%s.create(%s, {o:'v', col:0, row:3, swing:'b'})" % (O, RT))["opening"]
    page.wait_for_timeout(400)
    body_box = page.locator(".furn-body").bounding_box()
    bp = page.locator(".opn-open[data-op=\"%s\"] .opn-break" % pas["id"]).bounding_box()
    bd = page.locator(".opn-open[data-op=\"%s\"] .opn-break" % por["id"]).bounding_box()
    check("plan | un passage sur le bord n'interrompt pas le cadre du logement", bp["y"] + bp["height"] <= body_box["y"] + body_box["height"] - 4 + 0.5, (bp, body_box))
    check("plan | une porte sur le bord n'interrompt pas le cadre du logement", bd["x"] >= body_box["x"] + 4 - 0.5, (bd, body_box))
    check("plan | données valides", js(page, "Rangement.models.validateData(JSON.parse(localStorage.getItem('rangement.data'))).ok"))
    check("plan | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_room(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    sid = loc_id(page, "Séjour")
    page.goto(base + "#/l/" + sid)
    page.wait_for_function("document.querySelector('#pane-detail .detail-title').textContent === 'Séjour'")
    page.wait_for_selector(".furn-body[data-fit]")
    js(page, "%s.setGrid('%s', {cols:4, rows:3})" % (F, sid))
    top = js(page, "%s.create('%s', {o:'h', row:0, col:0, len:2, kind:'fenetre'})" % (O, sid))["opening"]     # devant le meuble (case 0,0)
    lef = js(page, "%s.create('%s', {o:'v', col:0, row:0, kind:'fenetre'})" % (O, sid))["opening"]            # à gauche du meuble
    far = js(page, "%s.create('%s', {o:'h', row:3, col:1, kind:'coulissante'})" % (O, sid))["opening"]        # en bas, cases vides
    page.wait_for_timeout(500)
    meuble = cell_rect(page, "Meuble")
    gt, gl = glass(page, top["id"]), glass(page, lef["id"])
    check("pièce | fenêtre devant un meuble : les deux lignes restent hors de la case du meuble", max(gt[0][3], gt[1][3]) <= meuble[1] + 0.5, (gt, meuble))
    check("pièce | fenêtre à gauche d'un meuble : les deux lignes restent hors de la case", max(gl[0][2], gl[1][2]) <= meuble[0] + 0.5, (gl, meuble))
    br = js(page, '''(function(){var r=document.querySelector(\'.opn-open[data-op="%s"] .opn-break\').getBoundingClientRect(); return [r.left,r.top,r.right,r.bottom];})()''' % top["id"])
    check("pièce | la coupure n'entame pas le contour du meuble", br[3] <= meuble[1] + 0.5, (br, meuble))
    body_top = js(page, "document.querySelector('.furn-body').getBoundingClientRect().top")
    check("pièce | les lignes ne touchent pas le côté du meuble (au moins 4 px de jeu)", max(gt[0][3], gt[1][3]) <= meuble[1] - 4 and max(gl[0][2], gl[1][2]) <= meuble[0] - 4, (gt, gl, meuble))
    check("pièce | la fenêtre interrompt le cadre (les murs de la pièce) et les lignes sont sur l'épaisseur du mur", br[1] <= body_top + 0.5 and br[3] >= body_top + 4 - 0.5 and abs((gt[0][1] + gt[1][3]) / 2 - (body_top + 2)) <= 1.5, (gt, br, body_top))
    check("pièce | les deux lignes restent dans la zone du mur (cadre et marge), pas au-delà du cadre", min(gt[0][1], gt[1][1]) >= js(page, "document.querySelector('.furn-body').getBoundingClientRect().top") - 1)
    gf = glass(page, far["id"])
    check("pièce | sans meuble devant, la coulissante est dessinée comme la fenêtre (même décalage vers l'extérieur)", abs((gf[0][1] + gf[1][3]) / 2 - js(page, "document.querySelector('.furn-grid[data-zone=body]').getBoundingClientRect().bottom") - 10) <= 1.5)
    # toutes les ouvertures de la pièce interrompent le cadre (murs de la pièce)
    pas = js(page, "%s.create('%s', {o:'v', col:4, row:1})" % (O, sid))["opening"]
    por = js(page, "%s.create('%s', {o:'h', row:3, col:3, swing:'a'})" % (O, sid))["opening"]
    page.wait_for_timeout(400)
    bbox = page.locator(".furn-body").bounding_box()
    bp = page.locator(".opn-open[data-op=\"%s\"] .opn-break" % pas["id"]).bounding_box()
    bd = page.locator(".opn-open[data-op=\"%s\"] .opn-break" % por["id"]).bounding_box()
    check("pièce | un passage sur le bord interrompt le cadre", bp["x"] + bp["width"] >= bbox["x"] + bbox["width"] - 0.5 and bp["x"] <= bbox["x"] + bbox["width"] - 8, (bp, bbox))
    check("pièce | une porte sur le bord interrompt le cadre", bd["y"] + bd["height"] >= bbox["y"] + bbox["height"] - 0.5, (bd, bbox))
    # écran replié
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("document.documentElement.dataset.panes === '1'")
    page.wait_for_timeout(500)
    meuble = cell_rect(page, "Meuble")
    gt = glass(page, top["id"])
    check("pièce | écran replié : toujours hors de la case du meuble", max(gt[0][3], gt[1][3]) <= meuble[1] + 0.5, (gt, meuble))
    check("pièce | pas de défilement horizontal", js(page, "document.documentElement.scrollWidth - window.innerWidth") <= 0)
    check("pièce | aucune erreur console", not errors, errors)
    ctx.close()


def main():
    server = QuietServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/index.html" % server.server_address[1]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        scenario_plan(browser, base)
        scenario_room(browser, base)
        browser.close()
    failed = [r for r in results if not r[1]]
    print("\n%d tests, %d échec(s)" % (len(results), len(failed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
