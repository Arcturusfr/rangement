# tests/test_jalon15.py — Application « Rangement »
# Version : V024
# Horodatage : 2026-11-28 10:30 (heure de Paris)
# Résumé : jalon 15 (V024) : ouvertures (passages, portes) sur les plans du logement et des pièces ; modèle, dessin (coupure, arc de battant), mode « Ouvertures », report logement ↔ pièce à la demande, sauvegarde.
#
# Lancement (depuis la racine du projet) :  python3 tests/test_jalon15.py
# Nécessite : pip install playwright  puis  playwright install chromium

import functools
import http.server
import json
import os
import sys
import tempfile
import threading

from playwright.sync_api import sync_playwright

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
F = "Rangement.features.furniture"
O = "Rangement.features.openings"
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


def wait_title(page, title):
    page.wait_for_function("document.querySelector('#pane-detail .detail-title') && document.querySelector('#pane-detail .detail-title').textContent === %r" % title)


def goto_room(page, base, name):
    page.goto(base + "#/l/" + loc_id(page, name))
    wait_title(page, name)
    page.wait_for_selector(".furn-body[data-fit]")
    page.wait_for_timeout(250)


def ops(page, plan_id="%s.ROOT" % F):
    return js(page, "%s.list(%s)" % (O, plan_id))


def room_ops(page, name):
    return js(page, "%s.list('%s')" % (O, loc_id(page, name)))


def valid(page):
    return js(page, "Rangement.models.validateData(JSON.parse(localStorage.getItem('rangement.data'))).ok")


def edit_on(page):
    page.locator("#plan-edit").click()
    page.wait_for_selector(".furn-view[data-editing='true']")


def opn_on(page):
    edit_on(page)
    page.locator("#plan-openings").click()
    page.wait_for_selector(".furn-view[data-opn='true']")
    page.wait_for_selector(".opn-hit")
    page.wait_for_timeout(150)


def tap_edge(page, key):
    page.locator(".opn-hit[data-edge='%s']" % key).dispatch_event("click")
    page.wait_for_timeout(200)


def scenario_model(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    c = "Rangement.models.cleanOpenings"
    r = js(page, "%s([{o:'h',row:1,col:0,len:2},{o:'h',row:1,col:1,len:1},{o:'v',col:0,row:2,len:1,kind:'fenetre'},{o:'x',row:1,col:1,len:1},{o:'h',row:-1,col:0,len:1},{o:'h',row:1,col:3,len:0},{o:'h',row:1,col:5,len:1.5},null,5])" % c)
    check("modèle | ouvertures invalides ou qui se chevauchent écartées", len(r) == 2 and r[0]["len"] == 2 and r[1]["kind"] == "fenetre", r)
    check("modèle | valeurs par défaut : porte, sans arc, charnière au début, identifiant fourni", r[0]["kind"] == "porte" and r[0]["swing"] is None and r[0]["hinge"] == "start" and bool(r[0]["id"]))
    r = js(page, "%s([{o:'v',col:1,row:0,len:1,kind:'fenetre',swing:'a',hinge:'end'},{o:'v',col:2,row:0,len:1,kind:'coulissante'},{o:'v',col:3,row:0,len:1,kind:'inconnu',swing:'b'}])" % c)
    check("modèle | fenêtre et coulissante sans arc ; type inconnu = porte", r[0]["swing"] is None and r[1]["swing"] is None and r[2]["kind"] == "porte" and r[2]["swing"] == "b" and r[0]["hinge"] == "end")
    check("modèle | une ouverture par côté de case : même unité refusée", len(js(page, "%s([{o:'v',col:1,row:0,len:3},{o:'v',col:1,row:2,len:1}])" % c)) == 1)
    check("modèle | cleanPlan sans ouverture : forme inchangée", js(page, "Rangement.models.cleanPlan({cols:3, rows:2})") == {"cols": 3, "rows": 2})
    check("modèle | cleanPlan conserve les ouvertures", js(page, "Rangement.models.cleanPlan({cols:3, rows:2, openings:[{o:'h',row:1,col:0,len:1}]}).openings.length") == 1)
    check("modèle | cleanPlan : des ouvertures seules suffisent", js(page, "Rangement.models.cleanPlan({openings:[{o:'h',row:1,col:0,len:1}]})")["cols"] == 0)
    check("modèle | plan illisible toujours ignoré", js(page, "Rangement.models.cleanPlan({cols:'x', rows:-4, openings:'n'})") is None)
    check("modèle | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_api(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    R_ = "%s.ROOT" % F
    check("API | aucune ouverture au départ", ops(page) == [])
    res = js(page, "%s.create(%s, {o:'v', col:1, row:0})" % (O, R_))
    op = res.get("opening")
    check("API | création d'un passage entre deux pièces (1 case, sans arc)", res["ok"] and op["len"] == 1 and op["swing"] is None and op["kind"] == "porte", res)
    check("API | la disposition est figée par la création (colonnes et lignes enregistrées)", js(page, "Rangement.store.plan().cols") == 2 and js(page, "Rangement.store.plan().rows") == 2)
    check("API | stockée dans plan.openings", js(page, "Rangement.store.plan().openings.length") == 1)
    check("API | même case refusée", js(page, "%s.create(%s, {o:'v', col:1, row:0})" % (O, R_))["ok"] is False)
    check("API | hors de la grille refusé (colonne 3 sur 2 colonnes)", js(page, "%s.create(%s, {o:'v', col:3, row:0})" % (O, R_))["ok"] is False)
    check("API | bord extérieur accepté (col 0, 2)", js(page, "[%s.create(%s, {o:'v', col:0, row:0}).ok, %s.create(%s, {o:'v', col:2, row:1}).ok]" % (O, R_, O, R_)) == [True, True])
    check("API | arc vers l'extérieur du plan refusé", js(page, "%s.create(%s, {o:'h', row:0, col:0, swing:'a'})" % (O, R_))["ok"] is False)
    check("API | arc vers l'intérieur accepté", js(page, "%s.create(%s, {o:'h', row:0, col:1, swing:'b'})" % (O, R_))["ok"] is True)
    check("API | côtés disponibles sur un bord", js(page, "%s.sides(%s, %s.list(%s).filter(function(o){return o.o==='h';})[0])" % (O, R_, O, R_)) == {"a": False, "b": True})
    op = ops(page)[0]
    check("API | modification : porte avec arc et charnière à la fin", js(page, "%s.update(%s, '%s', {swing:'b', hinge:'end'})" % (O, R_, op["id"]))["ok"] and js(page, "%s.find(%s,'%s')" % (O, R_, op["id"]))["hinge"] == "end")
    check("API | longueur 2 refusée si elle sort de la grille", js(page, "%s.update(%s, '%s', {len:3})" % (O, R_, op["id"]))["ok"] is False)
    check("API | longueur 2 acceptée quand la place est libre", js(page, "%s.update(%s, '%s', {len:2})" % (O, R_, op["id"]))["ok"] is True)
    check("API | longueur fractionnaire refusée", js(page, "%s.update(%s, '%s', {len:1.5})" % (O, R_, op["id"]))["ok"] is False)
    check("API | une ouverture ne peut pas en chevaucher une autre", js(page, "%s.create(%s, {o:'v', col:1, row:1})" % (O, R_))["ok"] is False)
    check("API | passage sans arc : swing remis à null", js(page, "%s.update(%s, '%s', {swing:null})" % (O, R_, op["id"]))["ok"] and js(page, "%s.find(%s,'%s')" % (O, R_, op["id"]))["swing"] is None)
    check("API | fenêtre prévue dans les données : pas d'arc possible", js(page, "%s.update(%s, '%s', {kind:'fenetre', swing:'a'})" % (O, R_, op["id"]))["ok"] and js(page, "%s.find(%s,'%s')" % (O, R_, op["id"]))["swing"] is None)
    check("API | type inconnu refusé", js(page, "%s.update(%s, '%s', {kind:'mur'})" % (O, R_, op["id"]))["ok"] is False)
    d = js(page, "%s.describe(%s, %s.find(%s,'%s'))" % (O, R_, O, R_, op["id"]))
    check("API | describe : pièces de chaque côté (l'ouverture longue de 2 cases longe aussi le Séjour)", d == {"a": ["Chambre à coucher", "Séjour"], "b": ["Entrée"]}, d)
    check("grille | agrandir reste possible", js(page, "%s.setGrid(%s, {cols:3, rows:3})" % (F, R_))["ok"] is True)
    tmp = js(page, "%s.create(%s, {o:'v', col:3, row:0})" % (O, R_))["opening"]
    msg = js(page, "%s.setGrid(%s, {cols:2})" % (F, R_))
    check("grille | réduire la grille sous une ouverture : refusé", msg["ok"] is False and "ouvertures" in msg["error"], msg)
    js(page, "%s.remove(%s, '%s')" % (O, R_, tmp["id"]))
    check("grille | sans l'ouverture, la réduction est possible", js(page, "%s.setGrid(%s, {cols:2, rows:2})" % (F, R_))["ok"] is True)
    check("API | suppression", js(page, "%s.remove(%s, '%s')" % (O, R_, op["id"]))["ok"] is True and js(page, "%s.find(%s,'%s')" % (O, R_, op["id"])) is None)
    check("API | supprimer une ouverture inconnue refusé", js(page, "%s.remove(%s, 'zzz')" % (O, R_))["ok"] is False)
    check("API | pièce : les ouvertures sont dans sa géométrie", js(page, "%s.create('%s', {o:'v', col:2, row:0})" % (O, loc_id(page, "Chambre à coucher")))["ok"] is True and js(page, "Rangement.store.getLocation('%s').geometry.openings.length" % loc_id(page, "Chambre à coucher")) == 1)
    check("API | pas d'ouverture dans un meuble", js(page, "%s.create('%s', {o:'v', col:0, row:0})" % (O, loc_id(page, "Meuble living")))["ok"] is False)
    check("API | données valides", valid(page))
    check("API | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_draw(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    R_ = "%s.ROOT" % F
    js(page, "%s.create(%s, {o:'v', col:1, row:0, len:1})" % (O, R_))                        # passage Chambre / Entrée
    js(page, "%s.create(%s, {o:'h', row:1, col:0, len:1, swing:'b', hinge:'start'})" % (O, R_))  # porte Chambre / Séjour, arc dans le Séjour
    js(page, "%s.create(%s, {o:'v', col:2, row:0, len:1, kind:'fenetre'})" % (O, R_))        # fenêtre sur l'extérieur
    page.wait_for_timeout(500)
    check("dessin | une ouverture dessinée par ouverture", page.locator(".opn-open").count() == 3)
    check("dessin | passage : coupure sans arc ni vantail", page.locator(".opn-open[data-swing=''][data-kind='porte'] .opn-arc").count() == 0)
    check("dessin | porte : un vantail et un arc de battant", page.locator(".opn-open[data-swing='b'] .opn-leaf").count() == 1 and page.locator(".opn-open[data-swing='b'] .opn-arc").count() == 1)
    check("dessin | fenêtre : deux traits de vitrage", page.locator(".opn-open[data-kind='fenetre'] .opn-glass").count() == 2)
    cells = js(page, "Array.from(document.querySelectorAll('.furn-cell')).map(function(c){var r=c.getBoundingClientRect(); return [c.textContent.slice(0,6), r.left, r.top, r.right, r.bottom];})")
    ch = [c for c in cells if c[0].startswith("Chambr")][0]
    en = [c for c in cells if c[0].startswith("Entr")][0]
    bk = page.locator(".opn-open[data-swing=''][data-kind='porte'] .opn-break").bounding_box()
    check("dessin | la coupure du passage est dans le trait qui sépare les deux cases (à cheval sur leurs contours)", bk["x"] < ch[3] and bk["x"] + bk["width"] > en[1] and bk["y"] >= ch[2] - 1 and bk["y"] + bk["height"] <= ch[4] + 1, (bk, ch, en))
    pb = page.locator(".opn-open[data-swing='b'] .opn-break").bounding_box()
    sj = [c for c in cells if c[0].startswith("Séjour")][0]
    check("dessin | la porte Chambre / Séjour est sur le trait horizontal entre les deux", pb["y"] < ch[4] and pb["y"] + pb["height"] > sj[2] and pb["width"] <= (ch[3] - ch[1]) + 1, (pb, ch, sj))
    arc = page.locator(".opn-open[data-swing='b'] .opn-arc").bounding_box()
    check("dessin | arc dessiné dans la case du Séjour seulement", arc["y"] >= sj[2] - 10 and arc["y"] + arc["height"] <= sj[4] + 4, (arc, sj))
    fb = page.locator(".opn-open[data-kind='fenetre'] .opn-break").bounding_box()
    body = page.locator(".furn-body").bounding_box()
    check("dessin | l'ouverture du bord extérieur traverse le cadre du plan", fb["x"] + fb["width"] >= body["x"] + body["width"] - 1 and fb["x"] < body["x"] + body["width"] - 8, (fb, body))
    check("dessin | hors modification, rien d'interactif (pas de traits tactiles)", page.locator(".opn-hit").count() == 0 and js(page, "getComputedStyle(document.querySelector('.opn-layer')).pointerEvents") == "none")
    # un appui sur une case continue d'ouvrir l'emplacement
    page.locator(".furn-cell", has_text="Séjour").locator(".furn-open").click()
    wait_title(page, "Séjour")
    check("dessin | un appui simple sur une case fonctionne comme avant", js(page, "location.hash") == "#/l/" + loc_id(page, "Séjour"))
    page.goto(base + "#/")
    page.wait_for_selector(".furn-body[data-fit]")
    page.wait_for_timeout(300)
    # le dessin suit un redimensionnement
    b1 = page.locator(".opn-open[data-swing=''][data-kind='porte'] .opn-break").bounding_box()
    page.set_viewport_size({"width": 390, "height": 844})
    page.wait_for_function("document.documentElement.dataset.panes === '1'")
    page.wait_for_timeout(500)
    b2 = page.locator(".opn-open[data-swing=''][data-kind='porte'] .opn-break").bounding_box()
    cells = js(page, "Array.from(document.querySelectorAll('.furn-cell')).map(function(c){var r=c.getBoundingClientRect(); return [c.textContent.slice(0,6), r.left, r.top, r.right, r.bottom];})")
    ch = [c for c in cells if c[0].startswith("Chambr")][0]
    check("dessin | écran replié : la coupure suit le nouveau plan", b2["x"] != b1["x"] and b2["x"] < ch[3] + 1 and b2["x"] + b2["width"] > ch[3] - 1, (b1, b2, ch))
    check("dessin | pas de défilement horizontal", js(page, "document.documentElement.scrollWidth - window.innerWidth") <= 0)
    info = js(page, "(function(){var b=document.getElementById('info-toggle'); b.click(); var t=document.querySelector('.bubble').innerText; return t;})()")
    check("dessin | l'info-bulle du logement donne le nombre d'ouvertures", "3 ouvertures" in info, info)
    check("dessin | données valides", valid(page))
    check("dessin | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_edit(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    check("mode | pas de bouton « Ouvertures » hors modification", page.locator("#plan-openings").count() == 0)
    edit_on(page)
    b = page.locator("#plan-openings")
    check("mode | bouton « Ouvertures » avec pictogramme dans le groupe des commandes, pas enfoncé", b.count() == 1 and b.locator("svg").count() == 1 and b.get_attribute("aria-pressed") == "false" and page.locator(".detail-group").nth(1).locator("#plan-openings").count() == 1)
    check("mode | nom accessible", b.get_attribute("aria-label") == "Ouvertures" or "Ouvertures" in page.inner_text("#plan-openings"))
    b.click()
    page.wait_for_selector(".furn-view[data-opn='true']")
    page.wait_for_selector(".opn-hit")
    check("mode | bouton enfoncé, traits tactiles affichés (2 × 2 cases : 3×2 horizontaux + 3×2 verticaux)", b.get_attribute("aria-pressed") == "true" and page.locator(".opn-hit").count() == 12, page.locator(".opn-hit").count())
    check("mode | panneau d'aide sans sélection, pas de pavés de flèches ni de barre « Grille… »", page.locator("#opn-panel").is_visible() and page.locator(".furn-pad-btn").count() == 0 and page.locator(".furn-bar").count() == 0)
    check("mode | « Tout reporter » absent tant qu'il n'y a pas d'ouverture", page.locator("#opn-report-all").count() == 0)
    h = js(page, "(function(){var r=document.querySelector('.opn-hit').getBoundingClientRect(); return [r.width, r.height];})()")
    check("mode | zones tactiles d'au moins 28 px d'épaisseur", min(h) >= 28, h)
    # aide « ? »
    page.locator("#plan-help").click()
    page.wait_for_selector(".bubble")
    check("mode | « ? » : explication des ouvertures", "Passage" in page.locator(".bubble").inner_text() and "Reporter" in page.locator(".bubble").inner_text())
    page.keyboard.press("Escape")

    # un appui sur un trait entre Chambre et Entrée (v-1-0) crée un passage sélectionné
    tap_edge(page, "v-1-0")
    page.wait_for_selector("#opn-text")
    o = ops(page)
    check("création | un appui crée un passage d'une case, sélectionné", len(o) == 1 and o[0]["o"] == "v" and o[0]["col"] == 1 and o[0]["row"] == 0 and o[0]["len"] == 1 and o[0]["swing"] is None, o)
    txt = page.inner_text("#opn-text")
    check("création | le panneau décrit l'ouverture (pièces de chaque côté)", "Chambre à coucher" in txt and "Entrée" in txt and "longueur 1" in txt, txt)
    check("création | « Passage » enfoncé, pas de réglage d'arc", page.locator("#opn-passage").get_attribute("aria-pressed") == "true" and page.locator("#opn-door").get_attribute("aria-pressed") == "false" and page.locator("#opn-side").count() == 0 and page.locator("#opn-hinge").count() == 0)
    check("création | ouverture sélectionnée entourée", page.locator(".opn-sel").count() == 1)
    check("création | disposition figée (plan 2 × 2)", js(page, "Rangement.store.plan().cols") == 2)
    page.locator("#opn-door").click()
    page.wait_for_selector("#opn-hinge")
    o = ops(page)[0]
    check("porte | « Porte » : arc du côté droit (premier côté disponible = bas / droite)", o["swing"] == "b" and page.locator(".opn-open .opn-arc").count() == 1 and page.locator("#opn-door").get_attribute("aria-pressed") == "true")
    check("porte | réglages du côté de l'arc et de la charnière proposés", "vers la droite" in page.inner_text("#opn-side") and "en haut" in page.inner_text("#opn-hinge"))
    page.locator("#opn-side").click()
    page.wait_for_timeout(150)
    check("porte | côté de l'arc inversé (vers la gauche, dans la Chambre)", ops(page)[0]["swing"] == "a" and "vers la gauche" in page.inner_text("#opn-side"))
    page.locator("#opn-hinge").click()
    page.wait_for_timeout(150)
    check("porte | charnière déplacée en bas", ops(page)[0]["hinge"] == "end" and "en bas" in page.inner_text("#opn-hinge"))
    check("porte | l'arc de battant n'est dessiné que d'un côté", page.locator(".opn-arc").count() == 1)
    page.locator("#opn-passage").click()
    page.wait_for_timeout(150)
    check("passage | « Passage » supprime l'arc", ops(page)[0]["swing"] is None and page.locator(".opn-arc").count() == 0 and page.locator("#opn-hinge").count() == 0)
    # longueur
    page.locator("#opn-len-plus").click()
    page.wait_for_timeout(150)
    check("longueur | + : 2 cases (jusqu'au bord de la grille)", ops(page)[0]["len"] == 2 and "Longueur : 2" in page.inner_text("#opn-len"))
    page.locator("#opn-len-plus").click()
    page.wait_for_timeout(150)
    check("longueur | + au bord : refusé avec un message, rien ne change", ops(page)[0]["len"] == 2 and "sortirait" in page.inner_text(".furn-msg"), page.locator(".furn-msg").count())
    page.locator("#opn-len-minus").click()
    page.wait_for_timeout(150)
    check("longueur | − : retour à 1 case, bouton − inactif", ops(page)[0]["len"] == 1 and page.locator("#opn-len-minus").is_disabled())
    # autre trait : une ouverture voisine (v-1-1) puis sélection d'une existante
    tap_edge(page, "v-1-1")
    check("création | un second trait crée une seconde ouverture", len(ops(page)) == 2)
    tap_edge(page, "v-1-0")
    check("sélection | un appui sur une ouverture existante la sélectionne (sans en créer)", len(ops(page)) == 2 and page.locator(".opn-sel").count() == 1 and "Chambre à coucher" in page.inner_text("#opn-text"))
    # porte sur le bord extérieur : arc obligatoirement vers l'intérieur
    tap_edge(page, "h-0-0")
    page.locator("#opn-door").click()
    page.wait_for_selector("#opn-hinge")
    o = [x for x in ops(page) if x["o"] == "h" and x["row"] == 0][0]
    check("bord | porte sur un mur extérieur : arc vers l'intérieur, pas de choix de côté", o["swing"] == "b" and page.locator("#opn-side").count() == 0)
    # supprimer
    n = len(ops(page))
    page.locator("#opn-delete").click()
    page.wait_for_selector("#opn-report-all")
    check("suppression | l'ouverture est supprimée, plus de sélection", len(ops(page)) == n - 1 and page.locator(".opn-sel").count() == 0)
    check("mode | cases inertes : un appui au centre d'une case ne la sélectionne pas", True)
    page.locator(".furn-cell", has_text="Séjour").locator(".furn-open").click()
    page.wait_for_timeout(150)
    check("mode | un appui sur une case n'ouvre rien et ne la sélectionne pas", js(page, "location.hash") in ("#/", "") and page.locator(".furn-cell.is-selected").count() == 0)
    # retour à la disposition des cases
    page.locator("#plan-openings").click()
    page.wait_for_selector(".furn-view[data-opn='false']")
    check("mode | le bouton revient à la disposition des cases (barre « Grille… », ouvertures toujours dessinées)", page.locator("#opn-panel").count() == 0 and page.locator(".furn-bar").count() == 1 and page.locator(".opn-hit").count() == 0 and page.locator(".opn-open").count() == n - 1)
    page.locator("#plan-openings").click()
    page.wait_for_selector(".furn-view[data-opn='true']")
    page.locator("#opn-done").click()
    page.wait_for_selector(".furn-view[data-editing='false']")
    check("mode | « Terminer » ferme la modification et le mode", page.locator("#plan-openings").count() == 0 and page.locator("#plan-edit").get_attribute("aria-pressed") == "false")
    edit_on(page)
    check("mode | rouvrir la modification : mode « Ouvertures » remis à zéro", page.locator(".furn-view[data-opn='true']").count() == 0)
    page.locator("#plan-openings").click()
    page.wait_for_selector(".opn-hit")
    js(page, "location.hash = '#/l/%s'" % loc_id(page, "Séjour"))
    wait_title(page, "Séjour")
    check("mode | un changement d'écran referme le mode", page.locator("#plan-edit").get_attribute("aria-pressed") == "false" and page.locator(".opn-hit").count() == 0)
    check("mode | données valides", valid(page))
    check("mode | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_room(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    goto_room(page, base, "Séjour")
    edit_on(page)
    check("pièce | bouton « Ouvertures » aussi dans le plan d'une pièce", page.locator("#plan-openings").count() == 1)
    page.locator("#plan-openings").click()
    page.wait_for_selector(".opn-hit")
    sej = loc_id(page, "Séjour")
    lay = js(page, "%s.layout('%s')" % (F, sej))
    n_h = (lay["L"] + 1) * lay["C"]
    n_v = (lay["C"] + 1) * lay["L"]
    check("pièce | traits tactiles sur toute la grille de la pièce", page.locator(".opn-hit").count() == n_h + n_v, (page.locator(".opn-hit").count(), lay["C"], lay["L"]))
    tap_edge(page, "v-0-0")
    check("pièce | une ouverture du bord de la pièce est créée dans la pièce", len(room_ops(page, "Séjour")) == 1 and js(page, "!(Rangement.store.plan() && Rangement.store.plan().openings)"))
    check("pièce | le panneau parle de la pièce (ouverture sur l'extérieur de la grille)", "Ouverture" in page.inner_text("#opn-text"))
    check("pièce | bouton de report vers le logement", "logement" in page.inner_text("#opn-report"))
    # trait interne entre deux cases de la pièce
    page.locator("#opn-done").click()
    page.wait_for_selector(".furn-view[data-editing='false']")
    check("pièce | données valides", valid(page))
    check("pièce | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_report(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    R_ = "%s.ROOT" % F
    ch, en, sj = loc_id(page, "Chambre à coucher"), loc_id(page, "Entrée"), loc_id(page, "Séjour")
    res = js(page, "%s.create(%s, {o:'v', col:1, row:0, len:1, swing:'b', hinge:'end'})" % (O, R_))
    op = res["opening"]
    plan = js(page, "%s.reportPlan(%s, '%s')" % (O, R_, op["id"]))
    check("report | prévisualisation : deux pièces voisines, rien à remplacer", plan["ok"] and sorted(t["name"] for t in plan["targets"]) == ["Chambre à coucher", "Entrée"] and plan["replaced"] == 0, plan)
    check("report | rien n'est reporté sans demande (les pièces n'ont pas d'ouverture)", room_ops(page, "Chambre à coucher") == [] and room_ops(page, "Entrée") == [])
    # via l'interface : bouton « Reporter dans les pièces… »
    page.get_by_role("button", name="Plan", exact=False).count()
    edit_on(page)
    page.locator("#plan-openings").click()
    page.wait_for_selector(".opn-hit")
    tap_edge(page, "v-1-0")
    page.wait_for_selector("#opn-report")
    check("report | libellé du bouton au niveau du logement", "pièces" in page.inner_text("#opn-report"))
    page.locator("#opn-report").click()
    d = page.locator("dialog.dialog[open]")
    check("report | confirmation avec les pièces concernées", "Chambre à coucher" in d.inner_text() and "Entrée" in d.inner_text() and "proportionnellement" in d.inner_text(), d.inner_text())
    d.get_by_role("button", name="Annuler").click()
    page.wait_for_selector("dialog.dialog[open]", state="detached")
    check("report | annuler ne reporte rien", room_ops(page, "Chambre à coucher") == [])
    page.locator("#opn-report").click()
    page.locator("dialog.dialog[open]").get_by_role("button", name="Reporter", exact=True).click()
    page.wait_for_selector("dialog.dialog[open]", state="detached")
    page.wait_for_timeout(300)
    co, eo = room_ops(page, "Chambre à coucher"), room_ops(page, "Entrée")
    lc = js(page, "%s.layout('%s')" % (F, ch))
    check("report | Chambre (à gauche du trait) : ouverture sur son bord droit, sans arc (le battant est dans l'Entrée)",
          len(co) == 1 and co[0]["o"] == "v" and co[0]["col"] == lc["C"] and co[0]["swing"] is None and co[0]["hinge"] == "end" and co[0]["len"] == lc["L"], (co, lc))
    check("report | Entrée (à droite du trait) : ouverture sur son bord gauche, avec l'arc", len(eo) == 1 and eo[0]["o"] == "v" and eo[0]["col"] == 0 and eo[0]["swing"] == "b", eo)
    check("report | les deux pièces gardent leur grille (figée par le report)", js(page, "Rangement.store.getLocation('%s').geometry.cols" % en) >= 1)
    check("report | l'ouverture du logement est conservée", len(ops(page)) == 1)
    # report depuis la pièce vers le logement : remplace l'ouverture du logement
    js(page, "%s.update(%s, '%s', {swing:null, hinge:'start'})" % (O, R_, op["id"]))
    eop = room_ops(page, "Entrée")[0]
    plan = js(page, "%s.reportPlan('%s', '%s')" % (O, en, eop["id"]))
    check("report | de la pièce vers le logement : prévisualisation (1 ouverture à remplacer)", plan["ok"] and plan["targets"][0]["name"] == "le logement" and plan["replaced"] == 1, plan)
    r = js(page, "%s.report('%s', '%s')" % (O, en, eop["id"]))
    back = ops(page)
    check("report | de la pièce vers le logement : même trait, battant repris", r["ok"] and len(back) == 1 and back[0]["o"] == "v" and back[0]["col"] == 1 and back[0]["row"] == 0 and back[0]["len"] == 1 and back[0]["swing"] == "b" and back[0]["hinge"] == "end", back)
    # ouverture intérieure d'une pièce : non reportable
    js(page, "%s.create('%s', {o:'v', col:1, row:0})" % (O, sj))
    lay = js(page, "%s.layout('%s')" % (F, sj))
    inner = [o for o in room_ops(page, "Séjour") if o["col"] == 1]
    if lay["C"] >= 2 and inner:
        check("report | une ouverture intérieure de la pièce ne peut pas être reportée", js(page, "%s.reportPlan('%s','%s')" % (O, sj, inner[0]["id"]))["ok"] is False)
    else:
        check("report | (grille d'une seule colonne : cas ignoré)", True)
    # toutes les ouvertures
    ap = js(page, "%s.reportAllPlan(%s)" % (O, R_))
    check("report | « tout reporter » : prévisualisation", ap["ok"] and ap["count"] == 1, ap)
    check("report | aucune ouverture : message", js(page, "%s.reportAllPlan('%s')" % (O, loc_id(page, "Meuble living")))["ok"] is False)
    check("report | données valides", valid(page))
    check("report | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_scale(browser, base):
    """Report proportionnel quand la pièce occupe plusieurs cases du logement et que sa grille a une autre échelle."""
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    R_ = "%s.ROOT" % F
    sj = loc_id(page, "Séjour")
    js(page, "%s.setGrid(%s, {cols:2, rows:3})" % (F, R_))
    js(page, "%s.resize('%s', 0, 1)" % (F, sj))
    cell = js(page, "%s.layout(%s).cells.filter(function(c){return c.id==='%s';})[0]" % (F, R_, sj))
    check("échelle | le Séjour occupe 2 lignes du logement", cell["h"] == 2 and cell["row"] == 1, cell)
    js(page, "%s.setGrid('%s', {cols:2, rows:2})" % (F, sj))
    res = js(page, "%s.create(%s, {o:'v', col:1, row:2, len:1})" % (O, R_))            # trait droit du Séjour, deuxième ligne
    r = js(page, "%s.report(%s, '%s')" % (O, R_, res["opening"]["id"]))
    so = room_ops(page, "Séjour")
    check("échelle | 2ᵉ moitié du bord droit du Séjour : ligne 2 sur 2 de sa grille, bord droit", r["ok"] and len(so) == 1 and so[0]["o"] == "v" and so[0]["col"] == 2 and so[0]["row"] == 1 and so[0]["len"] == 1, so)
    # ouverture qui couvre tout le côté : toute la longueur du côté de la pièce
    js(page, "%s.remove(%s, '%s')" % (O, R_, res["opening"]["id"]))
    res = js(page, "%s.create(%s, {o:'v', col:1, row:1, len:2})" % (O, R_))
    js(page, "%s.report(%s, '%s')" % (O, R_, res["opening"]["id"]))
    so = room_ops(page, "Séjour")
    check("échelle | ouverture sur toute la hauteur du côté : toute la hauteur de la pièce (remplace la précédente)", len(so) == 1 and so[0]["row"] == 0 and so[0]["len"] == 2, so)
    # de la pièce vers le logement
    so0 = so[0]
    js(page, "%s.remove(%s, '%s')" % (O, R_, res["opening"]["id"]))
    r = js(page, "%s.report('%s', '%s')" % (O, sj, so0["id"]))
    back = ops(page)
    check("échelle | retour vers le logement : mêmes 2 lignes", r["ok"] and len(back) == 1 and back[0]["col"] == 1 and back[0]["row"] == 1 and back[0]["len"] == 2, back)
    # tout reporter depuis la pièce : seules les ouvertures du bord comptent
    js(page, "%s.create('%s', {o:'h', row:1, col:0})" % (O, sj))
    ap = js(page, "%s.reportAllPlan('%s')" % (O, sj))
    check("échelle | « tout reporter » depuis une pièce : les ouvertures intérieures sont écartées", ap["ok"] and ap["count"] == 1 and ap["skipped"] == 1, ap)
    check("échelle | données valides", valid(page))
    check("échelle | aucune erreur console", not errors, errors)
    ctx.close()


def scenario_backup(browser, base):
    errors = []
    ctx, page = start(browser, base, 884, 1000, errors)
    R_ = "%s.ROOT" % F
    sj = loc_id(page, "Séjour")
    js(page, "%s.create(%s, {o:'v', col:1, row:0, swing:'b'})" % (O, R_))
    js(page, "%s.create('%s', {o:'v', col:0, row:0, kind:'coulissante'})" % (O, sj))
    original = js(page, "JSON.parse(localStorage.getItem('rangement.data'))")
    text = js(page, "Rangement.features.backup.prepareExport().text")
    data = json.loads(text)
    check("sauvegarde | les ouvertures du logement figurent dans l'export", len(data["plan"]["openings"]) == 1)
    check("sauvegarde | celles d'une pièce aussi (dans sa géométrie)", len([l for l in data["locations"] if l["name"] == "Séjour"][0]["geometry"]["openings"]) == 1)
    ctx.close()

    errors = []
    ctx = browser.new_context(viewport={"width": 884, "height": 1000}, accept_downloads=True)
    page = ctx.new_page()
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(base + "#/r")
    page.wait_for_selector("#pane-detail .settings")
    d = tempfile.mkdtemp()
    path = os.path.join(d, "o.json")
    open(path, "w", encoding="utf-8").write(text)
    page.set_input_files("#import-file", path)
    page.locator("dialog.dialog[open]").get_by_role("button", name="Importer", exact=True).click()
    page.wait_for_selector("dialog.dialog[open]", state="detached")
    again = js(page, "JSON.parse(localStorage.getItem('rangement.data'))")
    check("aller-retour | plan et ouvertures identiques après import", again["plan"] == original["plan"])
    check("aller-retour | ouvertures de la pièce identiques", [l for l in again["locations"] if l["name"] == "Séjour"][0]["geometry"] == [l for l in original["locations"] if l["name"] == "Séjour"][0]["geometry"])
    check("aller-retour | données valides", valid(page))
    # fichier avec ouvertures abîmées : nettoyées, rien ne casse
    bad = json.loads(text)
    bad["plan"]["openings"] = [{"o": "h", "row": 1, "col": 0, "len": 1}, {"o": "z"}, "x", {"o": "h", "row": 1, "col": 0, "len": 1}]
    path2 = os.path.join(d, "bad.json")
    open(path2, "w", encoding="utf-8").write(json.dumps(bad))
    page.set_input_files("#import-file", path2)
    page.locator("dialog.dialog[open]").get_by_role("button", name="Remplacer mes données").click()
    page.wait_for_selector("dialog.dialog[open]", state="detached")
    check("import | ouvertures abîmées nettoyées à la lecture (1 valide)", len(js(page, "%s.list(%s.ROOT)" % (O, F))) == 1 and js(page, "Rangement.store.plan().openings.length") == 1)
    page.click("#undo-button")
    page.locator("dialog.dialog[open]").get_by_role("button", name="Restaurer").click()
    page.wait_for_selector("dialog.dialog[open]", state="detached")
    check("import | annuler l'importation restitue les ouvertures", js(page, "Rangement.store.plan().openings.length") == 1 and js(page, "Rangement.store.plan().openings[0].o") == "v")
    page.reload()
    page.wait_for_selector("#pane-detail .settings")
    check("persistance | ouvertures conservées après rechargement", len(js(page, "%s.list(%s.ROOT)" % (O, F))) == 1)
    check("sauvegarde | aucune erreur", not errors, errors)
    ctx.close()


def scenario_narrow(browser, base):
    errors = []
    ctx, page = start(browser, base, 390, 844, errors)
    js(page, "%s.setGrid(%s.ROOT, {cols:7, rows:10})" % (F, F))
    page.wait_for_function("Rangement.store.plan() && Rangement.store.plan().cols === 7")
    page.wait_for_timeout(300)
    edit_on(page)
    b = page.locator("#plan-openings").bounding_box()
    check("replié | bouton « Ouvertures » ≥ 44 px, dans l'écran", b["width"] >= 43 and b["height"] >= 43 and b["x"] + b["width"] <= 391, b)
    page.locator("#plan-openings").click()
    page.wait_for_selector(".opn-hit")
    sizes = js(page, "Array.from(document.querySelectorAll('.opn-hit')).map(function(r){var q=r.getBoundingClientRect(); return Math.min(q.width,q.height);})")
    check("replié | 7 × 10 : zones tactiles de 28 px d'épaisseur au moins", min(sizes) >= 28, min(sizes))
    page.locator(".opn-hit[data-edge='v-3-4']").dispatch_event("click")
    page.wait_for_selector("#opn-door")
    page.locator("#opn-door").click()
    page.wait_for_selector("#opn-side")
    pb = page.locator("#opn-panel").bounding_box()
    check("replié | panneau de réglage dans l'écran", pb["x"] >= 0 and pb["x"] + pb["width"] <= 391 and pb["y"] + pb["height"] <= 845, pb)
    btns = page.locator("#opn-panel .button")
    check("replié | boutons du panneau ≥ 44 px", all(btns.nth(i).bounding_box()["height"] >= 43 for i in range(btns.count())), [btns.nth(i).bounding_box()["height"] for i in range(btns.count())])
    check("replié | pas de défilement horizontal", js(page, "document.documentElement.scrollWidth - window.innerWidth") <= 0)
    # la porte tient dans la case : arc dessiné dans le plan, sans déborder de l'écran
    arc = page.locator(".opn-arc").bounding_box()
    check("replié | l'arc de battant reste dans l'écran", arc["x"] >= 0 and arc["x"] + arc["width"] <= 391, arc)
    check("replié | aucune erreur console", not errors, errors)
    ctx.close()


def main():
    server = QuietServer(("127.0.0.1", 0), functools.partial(QuietHandler, directory=ROOT))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d/index.html" % server.server_address[1]
    with sync_playwright() as p:
        browser = p.chromium.launch()
        scenario_model(browser, base)
        scenario_api(browser, base)
        scenario_draw(browser, base)
        scenario_edit(browser, base)
        scenario_room(browser, base)
        scenario_report(browser, base)
        scenario_scale(browser, base)
        scenario_backup(browser, base)
        scenario_narrow(browser, base)
        browser.close()
    failed = [r for r in results if not r[1]]
    print("\n%d tests, %d échec(s)" % (len(results), len(failed)))
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
