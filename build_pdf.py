"""Genere le PDF academique a partir de compte-rendu.md.

Usage : python build_pdf.py
Dependances : markdown-it-py, PyMuPDF, et Microsoft Edge (impression HTML -> PDF).
Captures : les inserer dans le .md avec ![Legende](captures/fichier.png).
"""
import itertools
import re
import subprocess
import tempfile
from pathlib import Path

import fitz
from markdown_it import MarkdownIt

RACINE = Path(__file__).resolve().parent
SORTIE = RACINE / "Rapport Injections SQL THEO BIZET.pdf"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

# Page de garde
AUTEUR = "Théo BIZET"
DATE = "27 décembre 2026"
TITRE = "Sécurisation des données : injections SQL"
SOUS_TITRE = "Expérimentation des techniques d’injection sur un simulateur de failles et étude des protections"

CSS = """
@page { size: A4; margin: 25mm 23mm 23mm;
  @top-left { content: "Sécurisation des données : injections SQL"; font: italic 9pt Cambria, serif; color: #555; }
  @top-right { content: "Sécurisation des applications"; font: italic 9pt Cambria, serif; color: #555; }
  @bottom-center { content: counter(page); font: 10pt Cambria, serif; } }
@page :first { @top-left { content: none } @top-right { content: none } @bottom-center { content: none } }
body { margin: 0; font: 11pt/1.45 Cambria, Georgia, serif; color: #111; }
p, li { text-align: justify; hyphens: auto; orphans: 3; widows: 3; }
li { text-align: left; }
.garde { height: 245mm; display: flex; flex-direction: column; justify-content: space-between;
  text-align: center; break-after: page; }
.garde p, .garde .titre { text-wrap: balance; }
.garde p { text-align: center; margin: 1.5mm 0; hyphens: none; }
.garde .univ { font-size: 15pt; font-weight: bold; letter-spacing: .04em; }
.garde .type { font-size: 13pt; letter-spacing: .08em; margin-bottom: 7mm; }
.garde .titre { border-top: 1.2pt solid #1f3a5f; border-bottom: 1.2pt solid #1f3a5f; padding: 9mm 4mm;
  font-size: 25pt; font-weight: bold; line-height: 1.25; color: #1f3a5f; }
.garde .sous { font-size: 13pt; font-style: italic; margin-top: 7mm; }
.sommaire { break-after: page; }
.sommaire a { display: flex; color: inherit; text-decoration: none; margin: 1.3mm 0; }
.sommaire a.n2 { font-weight: bold; margin-top: 3.2mm; }
.sommaire a.n3 { padding-left: 7mm; }
.sommaire i { flex: 1; border-bottom: 1pt dotted #888; margin: 0 2mm 1.3mm; }
h2, h3, .h { color: #1f3a5f; break-after: avoid; }
h2, .h { font-size: 17pt; margin: 10mm 0 3mm; border-bottom: .6pt solid #1f3a5f; padding-bottom: 1.5mm; }
.h, nav + h2 { margin-top: 0; }
.h { font-weight: bold; }
h3 { font-size: 13pt; margin: 6mm 0 2mm; }
code { font: 9.3pt Consolas, monospace; background: #f1f3f5; padding: 0 1mm; overflow-wrap: anywhere; }
pre { background: #f6f7f8; border-left: 2pt solid #1f3a5f; padding: 2.5mm 3.5mm; line-height: 1.35;
  white-space: pre-wrap; break-inside: avoid; }
pre code { background: none; padding: 0; }
table { width: 100%; border-collapse: collapse; margin: 4mm 0; font-size: 10pt; }
tr { break-inside: avoid; }
th, td { border: .5pt solid #999; padding: 1.5mm 2.5mm; text-align: left; }
th { background: #e8edf3; }
blockquote { margin: 4mm 0; padding: .5mm 4mm; border-left: 2pt solid #aaa; color: #333; }
img { display: block; max-width: 100%; max-height: 88mm; margin: 0 auto; border: .5pt solid #bbb; }
figure { margin: 4mm 0 5mm; break-inside: avoid; }
figcaption { text-align: center; font-size: 9.5pt; font-style: italic; margin-top: 1.5mm; text-wrap: balance; }
"""


def lire_corps():
    """Corps HTML + liste des titres (niveau, ancre, texte)."""
    source = (RACINE / "compte-rendu.md").read_text(encoding="utf-8")
    source = source[source.index("\n## "):]  # l'en-tete du .md est remplace par la page de garde
    source = re.sub(r"^---$", "", source, flags=re.M)
    html = MarkdownIt("commonmark").enable("table").render(source)
    html = html.replace('<img src="', f'<img src="{RACINE.as_uri()}/')  # la page HTML est dans un dossier temporaire
    figures = itertools.count(1)
    html = re.sub(r'<p>(<img [^>]*alt="([^"]*)"[^>]*>)</p>',
                  lambda m: f"<figure>{m[1]}<figcaption>Figure {next(figures)} – {m[2]}</figcaption></figure>", html)
    titres, chapitre, section = [], 0, 0

    def ancrer(m):
        nonlocal chapitre, section
        niveau, texte, ancre = int(m[1]), m[2], f"s{len(titres)}"
        if niveau == 2:
            chapitre, section = chapitre + 1, 0
        else:
            section += 1
            if not texte[0].isdigit():  # sous-titre non numerote dans le .md
                texte = f"{chapitre}.{section} {texte}"
        titres.append((niveau, ancre, texte))
        return f'<h{niveau} id="{ancre}">{texte}</h{niveau}>'

    return re.sub(r"<h([23])>(.*?)</h\1>", ancrer, html), titres


def imprimer(corps, titres, pages, dossier):
    sommaire = "".join(
        f'<a class="n{n}" href="#{a}"><span>{t}</span><i></i><span>{p}</span></a>'
        for (n, a, t), p in zip(titres, pages)
    )
    html = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<title>{TITRE}</title><style>{CSS}</style></head><body>
<section class="garde">
<div><p class="univ">UNIVERSITÉ DE HAUTE-ALSACE</p><p>Master 2 MIAGE, option cybersécurité</p>
<p>Année universitaire 2026–2027</p></div>
<div><p class="type">COMPTE RENDU DE TRAVAUX PRATIQUES</p><div class="titre">{TITRE}</div>
<p class="sous">{SOUS_TITRE}</p></div>
<div><p>Réalisé par</p><p><b>{AUTEUR}</b></p><p style="margin-top:6mm">Module : Sécurisation des applications</p>
<p>Enseignant : M. Hammoudi</p><p style="margin-top:6mm">{DATE}</p></div>
</section>
<nav class="sommaire"><div class="h">Table des matières</div>{sommaire}</nav>
{corps}</body></html>"""
    page = dossier / "rapport.html"
    page.write_text(html, encoding="utf-8")
    pdf = dossier / "rapport.pdf"
    pdf.unlink(missing_ok=True)
    subprocess.run(
        [EDGE, "--headless", "--disable-gpu", "--no-pdf-header-footer",
         "--generate-pdf-document-outline", f"--user-data-dir={dossier / 'edge'}",
         f"--print-to-pdf={pdf}", page.as_uri()],
        check=True, capture_output=True, timeout=60,
    )
    return fitz.open(stream=pdf.read_bytes(), filetype="pdf")


def pages_des_titres(doc, titres):
    """Pages lues dans le plan (signets) genere par Edge a partir des h2/h3."""
    pages = [page for _, _, page in doc.get_toc()]
    assert len(pages) == len(titres), "plan du PDF incomplet"
    return pages


def main():
    corps, titres = lire_corps()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        dossier = Path(tmp)
        pages = pages_des_titres(imprimer(corps, titres, ["00"] * len(titres), dossier), titres)
        doc = imprimer(corps, titres, pages, dossier)
    assert pages_des_titres(doc, titres) == pages, "sommaire decale entre les deux passes"
    textes = [re.sub(r"<[^>]+>", "", t).replace("&amp;", "&") for _, _, t in titres]
    doc.set_toc([[n - 1, t, p] for (n, _, _), t, p in zip(titres, textes, pages)])
    doc.set_metadata({"title": TITRE, "author": AUTEUR, "subject": "Compte rendu de TP"})
    doc.save(SORTIE, garbage=3, deflate=True)
    print(f"{SORTIE.name} : {len(doc)} pages, {len(titres)} titres")


if __name__ == "__main__":
    main()
