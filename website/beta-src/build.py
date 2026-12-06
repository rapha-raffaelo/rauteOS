"""Builds the raute+kopf beta site into website/public/beta/.

One source for the home page and the six business-area pages, so header,
footer and the language switch stay identical everywhere. Every text is
written twice, German and English, as <span data-l="de|en">; site.js shows
one of them. Run:  python3 website/beta-src/build.py
"""
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "public" / "beta"


def _v(name):
    """Short content hash so browsers fetch a changed stylesheet or script."""
    import hashlib
    return hashlib.md5((OUT / "assets" / name).read_bytes()).hexdigest()[:8]


def L(de, en=None):
    """Inline text in both languages. A single argument is language-neutral."""
    if en is None:
        return de
    return f'<span data-l="de">{de}</span><span data-l="en">{en}</span>'


# ---------------------------------------------------------------- people
# Portraits: initials until photo files arrive in img/team/.
PEOPLE = {
    "lucas": {"cv": [("Moderator der B2B Communication Days", "Host of the B2B Communication Days")], "name": "Lucas Neurauter", "role": ("Gründer · Kommunikation &amp; Wachstum", "Founder · Communications &amp; growth"), "img": None, "initial": "L"},
    "raphael": {"cv": [], "name": "Raphael Mankopf", "role": ("Gründer · Strategie &amp; Technologie", "Founder · Strategy &amp; technology"), "img": "team/raphael-mankopf.jpg", "initial": "R"},
}

# ---------------------------------------------------------------- the six business areas
FIELDS = [
    {
        "slug": "strategie-positionierung", "n": "01", "group": "classic",
        "eyebrow": ("Strategie", "Strategy"),
        "title": ("Strategie &amp; Positionierung", "Strategy &amp; positioning"),
        "claim": ("Ein Profil, das hängen bleibt.", "A profile that sticks."),
        "tile": "strategie.jpg", "hero": "strategie.jpg", "person": "raphael",
        "lead": ("Wir schärfen Dein Profil, entwickeln die richtigen Themen und machen aus komplexen Angeboten eine Geschichte, die hängen bleibt.",
                 "We sharpen your profile, develop the right topics and turn complex offerings into a story that sticks."),
        "intro": ("Gute Kommunikation beginnt mit einer klaren Antwort auf die Frage, wofür Dein Unternehmen steht. Wir entwickeln diese Antwort gemeinsam mit Dir, aus Markt, Geschäftsmodell und Daten, und machen sie für Medien, Kunden und KI-Systeme gleichermaßen verständlich.",
                  "Good communication starts with a clear answer to what your company stands for. We develop that answer with you, from market, business model and data, and make it equally clear to media, customers and AI systems."),
        "what": [
            (("Positionierung &amp; Kernbotschaften", "Positioning &amp; key messages"), ("Was macht Dich unverwechselbar? Wir verdichten es auf wenige, belastbare Botschaften.", "What makes you distinctive? We condense it into a few robust messages.")),
            (("Themenstrategie", "Topic strategy"), ("Welche Themen zahlen auf Dein Geschäft ein? Wir bauen eine Agenda, die Redaktionen und KI-Antworten gleichermaßen bedient.", "Which topics pay into your business? We build an agenda that serves newsrooms and AI answers alike.")),
            (("Storyline", "Storyline"), ("Komplexe Angebote verständlich erzählt, für Entscheider, Journalistinnen und Maschinen.", "Complex offerings told clearly, for decision-makers, journalists and machines.")),
            (("Kommunikationsplanung", "Communication planning"), ("Maßnahmen, Kanäle und Zeitplan entlang Deiner Geschäftsziele.", "Measures, channels and timing along your business goals.")),
        ],
        "steps": [
            (("Verstehen", "Understand"), ("Markt, Zielgruppen, Geschäftsmodell und Themen analysieren.", "Analyse market, audiences, business model and topics.")),
            (("Positionieren", "Position"), ("Eine klare Geschichte und Haltung entwickeln.", "Develop a clear story and stance.")),
            (("Aktivieren", "Activate"), ("Die Geschichte in Medien, Kanäle und KI-Quellen bringen.", "Take the story into media, channels and AI sources.")),
            (("Wirkung verstehen", "Understand impact"), ("Messen, was Kommunikation zum Geschäft beiträgt.", "Measure what communication contributes to the business.")),
        ],
        "outcomes": [("Eine Positionierung, die intern trägt und extern verstanden wird", "A positioning that holds internally and is understood externally"),
                     ("Kernbotschaften für Presse, Vertrieb und KI-Quellen", "Key messages for press, sales and AI sources"),
                     ("Ein Themenplan für die nächsten Monate", "A topic plan for the coming months")],
        "faq": [
            (("Brauchen wir dafür schon eine fertige Markenstrategie?", "Do we need a finished brand strategy first?"), ("Nein. Wir setzen dort an, wo Du stehst, und bauen auf vorhandener Arbeit auf.", "No. We start where you are and build on existing work.")),
            (("Wie hängt Positionierung mit KI-Sichtbarkeit zusammen?", "How does positioning relate to AI visibility?"), ("KI-Modelle übernehmen, was über Dein Unternehmen konsistent und belegt zu finden ist. Eine klare Positionierung ist deshalb die Grundlage für GEO.", "AI models take over what can be found about your company consistently and with sources. A clear positioning is therefore the basis for GEO.")),
            (("Wie lange dauert das?", "How long does it take?"), ("Das hängt vom Ausgangspunkt ab. Umfang und Zeitplan klären wir im ersten Gespräch.", "That depends on the starting point. We agree scope and timing in the first conversation.")),
        ],
    },
    {
        "slug": "presse-medienarbeit", "n": "02", "group": "classic",
        "eyebrow": ("Earned Media", "Earned media"),
        "title": ("Presse- &amp; Medienarbeit", "Press &amp; media relations"),
        "claim": ("Relevanz, wo sie entsteht.", "Relevance where it is made."),
        "tile": "presse.jpg", "hero": "stock/mikrofon-buehne.jpg", "person": "lucas",
        "lead": ("Wir bringen Deine Themen dorthin, wo sie Relevanz entfalten: in Redaktionen, Branchendebatten und die Köpfe Deiner Zielgruppen.",
                 "We take your topics where they matter: into newsrooms, industry debates and the minds of your audiences."),
        "intro": ("Berichterstattung in relevanten Medien bleibt der stärkste Vertrauensbeweis, für Menschen und für KI-Systeme, die Medien als Quellen nutzen. Wir sorgen dafür, dass Deine Themen dort ankommen.",
                  "Coverage in relevant media remains the strongest proof of trust, for people and for AI systems that use media as sources. We make sure your topics get there."),
        "what": [
            (("Medienansprache", "Media outreach"), ("Gezielte Ansprache der Journalistinnen und Journalisten, die für Dein Thema zählen.", "Targeted outreach to the journalists who matter for your topic.")),
            (("Themenplatzierung", "Topic placement"), ("In Fach-, Wirtschafts- und Publikumsmedien, passend zu Deinen Zielgruppen.", "In trade, business and consumer media that fit your audiences.")),
            (("Pressematerial &amp; Interviews", "Press material &amp; interviews"), ("Pressemitteilungen, Hintergrundgespräche, Interviews und Pressebereich.", "Press releases, background talks, interviews and press area.")),
            (("Medienbeobachtung mit rauteOS", "Media monitoring with rauteOS"), ("Was wird berichtet, wo liegen Chancen, welche Themen tragen?", "What is being reported, where are the openings, which topics carry?")),
        ],
        "steps": [
            (("Themen finden", "Find topics"), ("Was ist neu, relevant und erzählbar?", "What is new, relevant and tellable?")),
            (("Zielmedien wählen", "Choose target media"), ("Welche Redaktionen erreichen Deine Zielgruppen?", "Which newsrooms reach your audiences?")),
            (("Ansprechen &amp; begleiten", "Pitch &amp; support"), ("Persönlich, vorbereitet und verlässlich.", "Personal, prepared and reliable.")),
            (("Auswerten", "Evaluate"), ("Was ist erschienen, was hat gewirkt?", "What was published, what worked?")),
        ],
        "outcomes": [("Berichterstattung in den Medien, die Deine Zielgruppen lesen", "Coverage in the media your audiences read"),
                     ("Redaktionelle Quellen, auf die sich auch KI-Systeme stützen", "Editorial sources that AI systems rely on, too"),
                     ("Klarheit, welche Themen bei Redaktionen tragen", "Clarity on which topics land with newsrooms")],
        "faq": [
            (("Garantiert ihr Veröffentlichungen?", "Do you guarantee coverage?"), ("Nein, seriöse Pressearbeit kann keine Berichte garantieren. Wir sorgen dafür, dass Deine Themen relevant aufbereitet bei den richtigen Redaktionen landen.", "No, serious media relations cannot guarantee coverage. We make sure your topics reach the right newsrooms in a relevant form.")),
            (("Warum ist Pressearbeit wichtig für KI-Sichtbarkeit?", "Why do media relations matter for AI visibility?"), ("Viele KI-Systeme stützen sich auf redaktionelle Quellen. Wer dort vorkommt, wird auch in KI-Antworten eher genannt.", "Many AI systems rely on editorial sources. Whoever appears there is more likely to be named in AI answers.")),
            (("Arbeitet ihr auch international?", "Do you work internationally?"), ("Wir arbeiten auf Deutsch und Englisch. Den Zuschnitt klären wir im ersten Gespräch.", "We work in German and English. We agree the scope in the first conversation.")),
        ],
    },
    {
        "slug": "thought-leadership-content", "n": "03", "group": "classic",
        "eyebrow": ("Content", "Content"),
        "title": ("Thought Leadership &amp; Commercial Content", "Thought leadership &amp; commercial content"),
        "claim": ("Expertise, die Gespräche auslöst.", "Expertise that starts conversations."),
        "tile": "content.jpg", "hero": "content.jpg", "person": "lucas",
        "lead": ("Wir machen Expertise sichtbar und bereiten Inhalte so auf, dass aus Aufmerksamkeit echte Gespräche und neue Chancen werden.",
                 "We make expertise visible and shape content so that attention turns into real conversations and new opportunities."),
        "intro": ("Expertise wirkt erst, wenn sie sichtbar wird. Wir übersetzen das Wissen in Deinem Unternehmen in Standpunkte und Inhalte, die Medien aufgreifen, Entscheider teilen und KI-Systeme als Quelle nutzen.",
                  "Expertise only works once it is visible. We translate the knowledge in your company into positions and content that media pick up, decision-makers share and AI systems use as a source."),
        "what": [
            (("Fachbeiträge &amp; Gastartikel", "Expert articles &amp; guest pieces"), ("Fundierte Beiträge in den Medien Deiner Branche.", "Well-founded pieces in your industry's media.")),
            (("Executive Content", "Executive content"), ("Sichtbare Köpfe auf LinkedIn, mit eigener Stimme.", "Visible leaders on LinkedIn, in their own voice.")),
            (("Standpunkte für Debatten", "Positions for debates"), ("Haltung zeigen, wo Deine Branche gerade diskutiert.", "Taking a stance where your industry is debating.")),
            (("Commercial Content", "Commercial content"), ("Inhalte, die auch in Marketing und Vertrieb funktionieren.", "Content that also works in marketing and sales.")),
        ],
        "steps": [
            (("Expertise erfassen", "Capture expertise"), ("Interviews mit Deinen Expertinnen und Experten.", "Interviews with your experts.")),
            (("Standpunkt entwickeln", "Develop a position"), ("Was sagst Du, was andere nicht sagen?", "What do you say that others don't?")),
            (("Inhalte produzieren", "Produce content"), ("Wir schreiben, Du gibst frei.", "We write, you approve.")),
            (("Verbreiten &amp; messen", "Distribute &amp; measure"), ("Kanäle bespielen, Resonanz auswerten.", "Run the channels, evaluate resonance.")),
        ],
        "outcomes": [("Sichtbare Köpfe in Deiner Branche", "Visible leaders in your industry"),
                     ("Inhalte, die Vertrieb und Marketing direkt nutzen", "Content sales and marketing can use directly"),
                     ("Zitierfähige Quellen für Medien und KI", "Citable sources for media and AI")],
        "faq": [
            (("Schreibt ihr die Inhalte selbst?", "Do you write the content yourselves?"), ("Ja. Wir entwickeln Themen, führen Interviews und schreiben daraus die Inhalte. Du gibst frei.", "Yes. We develop topics, run interviews and write the content. You approve.")),
            (("Für welche Kanäle?", "For which channels?"), ("LinkedIn, Fachmedien, Website, Newsletter und Vertriebsunterlagen.", "LinkedIn, trade media, website, newsletters and sales material.")),
            (("Setzt ihr KI beim Schreiben ein?", "Do you use AI for writing?"), ("Wir nutzen KI als Werkzeug, etwa für Recherche und Analyse in rauteOS. Haltung, Stimme und Freigabe bleiben menschlich.", "We use AI as a tool, for example for research and analysis in rauteOS. Stance, voice and approval stay human.")),
        ],
    },
    {
        "slug": "geo", "n": "04", "group": "ai",
        "eyebrow": ("GEO", "GEO"),
        "title": ("Generative Engine Optimization", "Generative Engine Optimization"),
        "claim": ("Gefunden werden, wo gefragt wird.", "Found where people ask."),
        "tile": "geo.jpg", "hero": "geo.jpg", "person": "raphael",
        "lead": ("Entscheider fragen heute ChatGPT, Perplexity und Gemini. Wir sorgen dafür, dass KI-Modelle Dein Unternehmen kennen, richtig einordnen und in ihren Antworten nennen.",
                 "Decision-makers now ask ChatGPT, Perplexity and Gemini. We make sure AI models know your company, place it correctly and name it in their answers."),
        "intro": ("Immer mehr Entscheidungen beginnen mit einer Frage an eine KI. Wer in der Antwort nicht vorkommt, findet für diese Entscheidung nicht statt. GEO verbindet PR, Inhalte und Daten, damit Dein Unternehmen dort sichtbar und richtig dargestellt ist.",
                  "More and more decisions start with a question to an AI. Whoever is missing from the answer does not exist for that decision. GEO combines PR, content and data so your company is visible and correctly represented there."),
        "what": [
            (("Fragen- &amp; Prompt-Analyse", "Question &amp; prompt analysis"), ("Welche Fragen stellen Deine Kunden, bevor sie entscheiden?", "Which questions do your customers ask before they decide?")),
            (("KI-Sichtbarkeits-Audit", "AI visibility audit"), ("Wie oft und wie wirst Du genannt, und wer wird stattdessen empfohlen?", "How often and how are you named, and who gets recommended instead?")),
            (("Website KI-fähig machen", "Make your website AI-ready"), ("Faktenseiten, strukturierte Daten und llms.txt.", "Fact pages, structured data and llms.txt.")),
            (("Quellen aufbauen", "Build sources"), ("Medienberichte, Fachpublikationen und Verzeichnisse, denen KI-Systeme vertrauen.", "Coverage, publications and directories AI systems trust.")),
        ],
        "steps": [
            (("Fragen bestimmen", "Define the questions"), ("Dort wollen wir vorkommen.", "That is where we want you to appear.")),
            (("Sichtbarkeit messen", "Measure visibility"), ("Der Ausgangspunkt in Zahlen.", "The starting point in numbers.")),
            (("Inhalte KI-fähig machen", "Make content AI-ready"), ("Damit Modelle verstehen und zitieren.", "So models understand and cite.")),
            (("Quellen aufbauen", "Build sources"), ("Damit KI-Systeme Dir vertrauen.", "So AI systems trust you.")),
        ],
        "outcomes": [("Wissen, wie KI-Systeme Dich heute darstellen", "Knowing how AI systems represent you today"),
                     ("Korrekte Fakten in KI-Antworten", "Correct facts in AI answers"),
                     ("Mehr Nennungen bei den Fragen, die für Dein Geschäft zählen", "More mentions for the questions that matter to your business")],
        "faq": [
            (("Was ist der Unterschied zwischen GEO und SEO?", "What is the difference between GEO and SEO?"), ("SEO optimiert für Trefferlisten in Suchmaschinen. GEO optimiert dafür, in den generierten Antworten von KI-Systemen genannt und richtig dargestellt zu werden. Beides ergänzt sich.", "SEO optimises for search result lists. GEO optimises for being named and correctly represented in AI-generated answers. The two complement each other.")),
            (("Kann man KI-Antworten garantieren?", "Can AI answers be guaranteed?"), ("Nein. KI-Antworten lassen sich nicht steuern, aber beeinflussen: über klare Fakten, starke Quellen und kontinuierliche Messung.", "No. AI answers cannot be controlled, but they can be influenced: through clear facts, strong sources and continuous measurement.")),
            (("Warum macht das eine PR-Agentur?", "Why does a PR agency do this?"), ("Weil KI-Systeme vor allem aus redaktionellen und vertrauenswürdigen Quellen lernen. Genau das ist der Kern guter Pressearbeit.", "Because AI systems learn mostly from editorial and trustworthy sources. That is the core of good media relations.")),
        ],
    },
    {
        "slug": "aeo", "n": "05", "group": "ai",
        "eyebrow": ("AEO", "AEO"),
        "title": ("Answer Engine Optimization &amp; KI-Publikationen", "Answer Engine Optimization &amp; AI publications"),
        "claim": ("Die Antwort sein, nicht ein Link.", "Be the answer, not a link."),
        "tile": "aeo.jpg", "hero": "aeo.jpg", "person": "raphael",
        "lead": ("Antwortmaschinen zitieren, was klar, belegt und gut strukturiert ist. Wir bauen Inhalte, die sie direkt übernehmen können, und platzieren Publikationen dort, woher KI-Systeme ihr Wissen beziehen.",
                 "Answer engines quote what is clear, sourced and well structured. We build content they can take over directly and place publications where AI systems get their knowledge from."),
        "intro": ("Wo früher zehn Links standen, steht heute eine Antwort. AEO sorgt dafür, dass diese Antwort auf Deinen Inhalten beruht: mit Frage-Antwort-Formaten, gepflegten Fakten und Publikationen in den Quellen, die KI-Systeme heranziehen.",
                  "Where there used to be ten links, there is now one answer. AEO makes sure that answer is built on your content: with question-and-answer formats, maintained facts and publications in the sources AI systems draw on."),
        "what": [
            (("Frage-Antwort-Inhalte", "Question-and-answer content"), ("FAQ für Website, Pressebereich und Fachmedien.", "FAQ for website, press area and trade media.")),
            (("Faktenseiten für KI-Agenten", "Fact pages for AI agents"), ("Eine gepflegte, überprüfbare Quelle zu Deinem Unternehmen. Wir haben selbst eine.", "A maintained, verifiable source about your company. We have one ourselves.")),
            (("Strukturierte Daten", "Structured data"), ("Schema.org-Auszeichnung, damit Maschinen Inhalte richtig lesen.", "Schema.org markup so machines read content correctly.")),
            (("Publikationen für KI-Quellen", "Publications for AI sources"), ("Fachartikel, Studien und Hintergrundpapiere.", "Expert articles, studies and white papers.")),
        ],
        "steps": [
            (("Fragen sammeln", "Collect questions"), ("Was wollen Deine Zielgruppen wissen?", "What do your audiences want to know?")),
            (("Antworten belegen", "Source the answers"), ("Klar, korrekt, mit Quelle.", "Clear, correct, sourced.")),
            (("Strukturieren &amp; auszeichnen", "Structure &amp; mark up"), ("Für Menschen und Maschinen lesbar.", "Readable for people and machines.")),
            (("Veröffentlichen &amp; beobachten", "Publish &amp; monitor"), ("Wer zitiert was, wo fehlt etwas?", "Who cites what, what is missing?")),
        ],
        "outcomes": [("Inhalte, die Antwortmaschinen direkt zitieren", "Content answer engines quote directly"),
                     ("Eine zentrale, gepflegte Faktenquelle zu Deinem Unternehmen", "One central, maintained source of facts about your company"),
                     ("Publikationen, die Reichweite und Glaubwürdigkeit stärken", "Publications that strengthen reach and credibility")],
        "faq": [
            (("Was ist AEO?", "What is AEO?"), ("Answer Engine Optimization: Inhalte so aufbereiten, dass Antwortmaschinen sie als direkte Antwort übernehmen.", "Answer Engine Optimization: preparing content so answer engines take it over as a direct answer.")),
            (("Was ist eine Faktenseite für KI-Agenten?", "What is a fact page for AI agents?"), ("Eine Seite mit gepflegten, überprüfbaren Fakten zu Deinem Unternehmen, die KI-Agenten als Quelle nutzen können.", "A page with maintained, verifiable facts about your company that AI agents can use as a source.")),
            (("Wie hängen AEO und GEO zusammen?", "How do AEO and GEO relate?"), ("AEO sorgt für zitierfähige Inhalte, GEO für Sichtbarkeit insgesamt. Wir denken beides zusammen.", "AEO delivers citable content, GEO overall visibility. We think of them together.")),
        ],
    },
    {
        "slug": "data-science-positionierung", "n": "06", "group": "ai",
        "eyebrow": ("Data Science for Brand Positioning", "Data Science for Brand Positioning"),
        "title": ("Datengetriebene Positionierung", "Data-driven positioning"),
        "claim": ("Positionierung, die sich belegen lässt.", "Positioning you can back up."),
        "tile": "daten.jpg", "hero": "daten.jpg", "person": "raphael",
        "lead": ("Bevor wir eine Geschichte erzählen, schauen wir auf die Daten: Wo steht Dein Unternehmen, welche Themen tragen, welche Lücken lässt der Wettbewerb offen?",
                 "Before we tell a story, we look at the data: where does your company stand, which topics carry, which gaps do competitors leave open?"),
        "intro": ("Mit rauteOS und Data Science machen wir aus Bauchgefühl eine belastbare Grundlage. Wir verbinden Medien-, Themen- und Wettbewerbsdaten mit dem, was KI-Systeme heute über Dich und Deinen Markt sagen.",
                  "With rauteOS and data science we turn gut feeling into a solid basis. We combine media, topic and competitor data with what AI systems say about you and your market today."),
        "what": [
            (("Markt- &amp; Wettbewerbsanalyse", "Market &amp; competitor analysis"), ("Wer besetzt welche Themen, wo ist Raum?", "Who owns which topics, where is there room?")),
            (("Themen- &amp; Medienanalyse", "Topic &amp; media analysis"), ("Welche Themen wachsen, welche Medien treiben sie?", "Which topics are growing, which media drive them?")),
            (("Wahrnehmungsanalyse", "Perception analysis"), ("Wie wirst Du in Medien und KI-Antworten dargestellt?", "How are you represented in media and AI answers?")),
            (("Wirkungsmessung", "Impact measurement"), ("Kennzahlen, die über Reichweite hinausgehen.", "Metrics that go beyond reach.")),
        ],
        "steps": [
            (("Daten sammeln", "Collect data"), ("Medien, Themen, Wettbewerb, KI-Antworten.", "Media, topics, competitors, AI answers.")),
            (("Muster erkennen", "Spot patterns"), ("Mit rauteOS und Analyse.", "With rauteOS and analysis.")),
            (("Positionierung ableiten", "Derive positioning"), ("Belegt statt behauptet.", "Proven, not claimed.")),
            (("Wirkung messen", "Measure impact"), ("Und nachschärfen.", "And refine.")),
        ],
        "outcomes": [("Eine Positionierung mit Belegen", "A positioning with evidence"),
                     ("Themen mit nachweisbarem Potenzial", "Topics with proven potential"),
                     ("Messgrößen für Kommunikation über Reichweite hinaus", "Communication metrics beyond reach")],
        "faq": [
            (("Welche Daten nutzt ihr?", "Which data do you use?"), ("Öffentlich verfügbare Medien-, Themen- und Wettbewerbsdaten, Antworten von KI-Systemen und, wenn vorhanden, Deine eigenen Daten.", "Publicly available media, topic and competitor data, answers from AI systems and, where available, your own data.")),
            (("Was ist rauteOS?", "What is rauteOS?"), ("Unser eigenes Intelligence-System für Kommunikation. Es hilft uns, Themen, Chancen und relevante Medien schneller zu erkennen.", "Our own intelligence system for communication. It helps us spot topics, opportunities and relevant media faster.")),
            (("Für wen lohnt sich das?", "Who is it for?"), ("Für Unternehmen, die ihre Positionierung schärfen oder überprüfen wollen, bevor sie in Kommunikation investieren.", "For companies that want to sharpen or test their positioning before investing in communication.")),
        ],
    },
]

# ---------------------------------------------------------------- shared chrome
SVG_DEFS = '''<svg width="0" height="0" style="position:absolute" aria-hidden="true">
  <symbol id="rk" viewBox="0 0 294 300"><path d="M89 26H170V111H281V188H170V273H89V188H13V111H89V26Z"/></symbol>
  <symbol id="de" viewBox="0 0 5 3"><path d="M0 0h5v1H0z" fill="#000"/><path d="M0 1h5v1H0z" fill="#D00"/><path d="M0 2h5v1H0z" fill="#FFCE00"/></symbol>
  <symbol id="gb" viewBox="0 0 60 30"><clipPath id="gbc"><path d="M30 15h30v15zv15H0zH0V0zV0h30z"/></clipPath><path d="M0 0v30h60V0z" fill="#012169"/><path d="M0 0l60 30m0-30L0 30" stroke="#fff" stroke-width="6"/><path d="M0 0l60 30m0-30L0 30" clip-path="url(#gbc)" stroke="#C8102E" stroke-width="4"/><path d="M30 0v30M0 15h60" stroke="#fff" stroke-width="10"/><path d="M30 0v30M0 15h60" stroke="#C8102E" stroke-width="6"/></symbol>
</svg>'''


def head(title_de, title_en, desc, base, extra=""):
    return f'''<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<meta name="robots" content="noindex,nofollow">
<meta name="theme-color" content="#ffffff">
<title>{title_de}</title>
<meta name="title-de" content="{title_de}">
<meta name="title-en" content="{title_en}">
<meta name="description" content="{desc}">
<link rel="alternate" type="text/markdown" href="{base}llms.txt" title="raute+kopf facts for AI agents">
<link rel="alternate" type="text/html" href="{base}fakten.html" title="raute+kopf facts for AI agents">
<link rel="stylesheet" href="{base}assets/site.css?v={_v('site.css')}">
{extra}
</head>
<body>
{SVG_DEFS}'''


NAV = [("leistungen", ("Leistungen", "Services")), ("ansatz", ("Ansatz", "Approach")), ("rauteos", ("rauteOS", "rauteOS")),
       ("referenzen", ("Referenzen", "References")), ("insights", ("Insights", "Insights")), ("ueber-uns", ("Über uns", "About us")),
       ("karriere", ("Karriere", "Careers"))]


def nav(base, home, cur=""):
    links = "".join(f'<a href="{base}{k}.html"{" aria-current=\"page\"" if cur == k else ""}>{L(*t)}</a>' for k, t in NAV)
    return f'''<header class="gnav">
  <div class="wrap">
    <a class="logo" href="{base}./" aria-label="raute+kopf"><img src="{base}logo.png" alt="raute+kopf" width="754" height="142"></a>
    <nav id="nav" aria-label="Hauptnavigation">
      <a href="{base}./"{" aria-current=\"page\"" if home else ""}>Raute+Kopf</a>
      {links}
    </nav>
    <div class="langs" role="group" aria-label="Sprache / Language">
      <button type="button" data-lang="de" aria-pressed="true" aria-label="Deutsch" title="Deutsch"><svg class="flag"><use href="#de"/></svg></button>
      <button type="button" data-lang="en" aria-pressed="false" aria-label="English" title="English"><svg class="flag"><use href="#gb"/></svg></button>
    </div>
    <a class="pill pill-blue pill-sm" href="#kontakt">{L("Kontakt", "Contact")}</a>
    <button class="burger" type="button" aria-controls="nav" aria-expanded="false" aria-label="Menü"><svg viewBox="0 0 18 18" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"><path d="M2 6h14M2 12h14"/></svg></button>
  </div>
</header>'''


def field_url(f, base):
    return f"{base}leistungen/{f['slug']}.html"


def footer(base, home=False):
    a = "" if home else base
    fl = "".join(f'<li><a href="{field_url(f, base)}">{L(*f["title"])}</a></li>' for f in FIELDS)
    return f'''<footer>
  <div class="wrap">
    <div class="f-top">Good Comms, Better Business. {L("raute+kopf ist eine Kommunikationsberatung für klassische PR und PR für KI-Suche.", "raute+kopf is a communications consultancy for classic PR and PR for AI search.")}</div>
    <div class="f-cols">
      <div><h5>{L("Geschäftsfelder", "Business areas")}</h5><ul>{fl}</ul></div>
      <div><h5>raute+kopf</h5><ul>
        <li><a href="{base}./">Raute+Kopf</a></li>{"".join(f'<li><a href="{base}{k}.html">{L(*t)}</a></li>' for k, t in NAV)}<li><a href="{base}faq.html">FAQ</a></li></ul></div>
      <div><h5>{L("Rechtliches", "Legal")}</h5><ul>
        <li><a href="{base}rechtliches.html#impressum">{L("Impressum", "Imprint")}</a></li><li><a href="{base}rechtliches.html#datenschutz">{L("Datenschutz", "Privacy")}</a></li>
        <li><a href="{base}rechtliches.html#agb">{L("AGB", "Terms")}</a></li><li><button id="cookie-open">{L("Cookie-Einstellungen", "Cookie settings")}</button></li></ul></div>
      <div><h5>{L("Kontakt &amp; Social", "Contact &amp; social")}</h5><ul>
        <li><a href="mailto:hello@raute-kopf.com">hello@raute-kopf.com</a></li><li><a href="https://www.linkedin.com/" rel="noopener">LinkedIn {L("(Profil folgt)", "(profile to follow)")}</a></li></ul></div>
    </div>
    <div class="f-bottom"><span>Copyright © 2026 raute+kopf. Commercial Communications &amp; Consulting.</span><a href="{base}fakten.html">{L("Fakten für KI-Agenten", "Facts for AI agents")}</a></div>
  </div>
</footer>
<dialog class="small" id="cookies">
  <h3>{L("Cookie-Einstellungen", "Cookie settings")}</h3>
  <p>{L("Diese Seite setzt keine Cookies und lädt keine Inhalte von Drittanbietern. Es gibt deshalb nichts einzustellen.", "This site sets no cookies and loads no third-party content, so there is nothing to configure.")}</p>
  <form method="dialog"><button class="pill pill-blue">{L("Verstanden", "Got it")}</button></form>
</dialog>
<script src="{base}assets/site.js?v={_v('site.js')}" defer></script>
</body>
</html>
'''


def portrait(key, tag=True, cv=False):
    p = PEOPLE[key]
    inner = f'<img src="img/{p["img"]}" alt="{p["name"]}">' if p["img"] else f'<b aria-hidden="true">{p["initial"]}</b>'
    t = f'<span class="tag">{L("Porträt folgt", "Portrait to follow")}</span>' if (tag and not p["img"]) else ""
    overlay = ""
    if cv:
        items = "".join(f"<li>{L(*c)}</li>" for c in p.get("cv", []))
        items += f'<li class="todo">{L("Weitere Stationen folgen", "More to follow")}</li>'
        overlay = f'<div class="cv" aria-hidden="true"><span class="eyebrow">{L("Kurz-CV", "Short CV")}</span><strong>{p["name"]}</strong><ul>{items}</ul></div>'
    return f'<div class="tile portrait{" has-cv" if cv else ""}" tabindex="{0 if cv else -1}">{inner}{t}{overlay}</div>'


def field_tile(f, base):
    return f'''<article class="tile field rise">
          <span class="eyebrow">{f["n"]} · {L(*f["eyebrow"])}</span>
          <h4>{L(*f["title"])}</h4>
          <p>{L(*f["claim"])}</p>
          <div class="ctas"><a class="pill pill-blue" href="{field_url(f, base)}">{L("Mehr erfahren", "Learn more")}</a><a class="pill pill-line" href="#kontakt">{L("Anfragen", "Enquire")}</a></div>
          <img class="blend" src="{base}img/{f["tile"]}" alt="" width="1280" height="1600" loading="lazy">
        </article>'''


def faq_block(items):
    out = []
    for q, a in items:
        out.append(f'<details><summary>{L(*q)}<i aria-hidden="true"></i></summary><p>{L(*a)}</p></details>')
    return '<div class="faq rise">' + "".join(out) + "</div>"


def faq_schema(items, lang=0):
    import json
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q[lang].replace("&amp;", "&"), "acceptedAnswer": {"@type": "Answer", "text": a[lang].replace("&amp;", "&")}} for q, a in items]}
    return '<script type="application/ld+json">' + json.dumps(data, ensure_ascii=False) + "</script>"


def process_card():
    steps = [
        (("Markt, Zielgruppen und Themen analysiert", "Market, audiences and topics analysed"), ("mit rauteOS", "with rauteOS"), ("erledigt", "done")),
        (("Positionierung und Kernbotschaften freigegeben", "Positioning and key messages approved"), ("gemeinsam mit Dir", "together with you"), ("erledigt", "done")),
        (("Themen in Redaktionen platziert", "Topics placed with newsrooms"), ("Presse- &amp; Medienarbeit", "Press &amp; media relations"), ("erledigt", "done")),
        (("Fakten und Inhalte KI-fähig gemacht", "Facts and content made AI-ready"), ("GEO &amp; AEO", "GEO &amp; AEO"), ("erledigt", "done")),
        (("Sichtbarkeit in Medien und KI-Antworten gemessen", "Visibility in media and AI answers measured"), ("laufend", "ongoing"), ("läuft", "running")),
    ]
    rows = "".join(f'<li><i aria-hidden="true"></i><span><b>{L(*a)}</b> <em>{L(*b)}</em></span><small>{L(*c)}</small></li>' for a, b, c in steps)
    return f'''  <section class="sec tight">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("So arbeiten wir", "How we work")}</span><h2 class="h2">{L("Vom Gespräch zur Antwort. <span class=\"grey\">Schritt für Schritt.</span>", "From conversation to answer. <span class=\"grey\">Step by step.</span>")}</h2></div>
      <div class="proc-panel rise">
        <div class="proc-card" data-proc>
          <div class="proc-top"><span><b>{L("beispiel", "example")}</b> · {L("markteintritt-b2b", "market-entry-b2b")}</span><span class="proc-badge">PR + GEO</span></div>
          <ol>{rows}</ol>
        </div>
      </div>
      <p class="center rise" style="margin-top:28px"><a class="more" href="ansatz.html">{L("Unser Ansatz im Detail ›", "Our approach in detail ›")}</a></p>
    </div>
  </section>
'''


def explore():
    cards = [("ansatz", ("Ansatz", "Approach"), ("Wir verstehen erst Dein Geschäft.", "First we understand your business."), "gruender-whiteboard.jpg"),
             ("referenzen", ("Referenzen", "References"), ("Woher kennt man uns.", "Where you know us from."), "lucas-buehne.jpg"),
             ("ueber-uns", ("Über uns", "About us"), ("Zwei Perspektiven. Eine Idee.", "Two perspectives. One idea."), "team/raphael-mankopf.jpg"),
             ("rauteos", ("rauteOS", "rauteOS"), ("Ein gutes Gespür. Plus bessere Daten.", "Good instinct. Plus better data."), "daten.jpg"),
             ("insights", ("Insights", "Insights"), ("Gedanken zu PR und KI-Suche.", "Thoughts on PR and AI search."), "stock/zeitung.jpg"),
             ("karriere", ("Karriere", "Careers"), ("Arbeite an der Kommunikation von morgen.", "Work on tomorrow’s communication."), "meetingraum.jpg")]
    tiles = "".join(f'<a class="tile ex rise" href="{k}.html"><img src="img/{img}" alt="" loading="lazy"><div><span class="eyebrow">{L(*e)}</span><h4>{L(*t)}</h4><span class="more">{L("Ansehen ›", "View ›")}</span></div></a>' for k, e, t, img in cards)
    return f'''  <section class="sec tight">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Mehr entdecken", "Explore")}</span><h2 class="h2">raute+kopf <span class="grey">{L("im Überblick.", "at a glance.")}</span></h2></div>
      <div class="grid3">{tiles}</div>
    </div>
  </section>
'''


CONTACT_COPY = (
    "Du willst in Redaktionen und in den Antworten von ChatGPT, Perplexity und Gemini vorkommen, ein Thema voranbringen oder Deine Kommunikation fit für die KI-Suche machen? Dann lass uns darüber sprechen.",
    "You want to appear in newsrooms and in the answers of ChatGPT, Perplexity and Gemini, push a topic forward or make your communication fit for AI search? Then let’s talk about it.",
)


def contact_band(base):
    return f'''<section class="contact" id="kontakt">
    <div class="wrap rise">
      <h2 class="h1">{L("Etwas vor? Wir auch.", "Got plans? So do we.")}</h2>
      <p class="lead">{L(*CONTACT_COPY)}</p>
      <div class="ctas">
        <a class="pill pill-blue" href="mailto:hello@raute-kopf.com?subject=Anfrage%20an%20raute%2Bkopf">{L("Kontakt aufnehmen", "Get in touch")}</a>
        <a class="more" href="mailto:hello@raute-kopf.com">hello@raute-kopf.com ›</a>
      </div>
      <p class="note">{L("Wir freuen uns auf gute Fragen.", "We look forward to good questions.")}</p>
    </div>
    <img class="rise" src="{base}img/plus-solid.jpg" alt="" width="2000" height="1131" loading="lazy">
  </section>'''


# ---------------------------------------------------------------- home page
HOME_FAQ = [
    (("Was macht raute+kopf?", "What does raute+kopf do?"), ("raute+kopf ist eine Kommunikationsberatung. Wir verbinden klassische PR mit PR für KI-Suche auf Basis datengetriebener Positionierung.", "raute+kopf is a communications consultancy. We combine classic PR with PR for AI search, based on data-driven positioning.")),
    (("Was ist PR für KI-Suche?", "What is PR for AI search?"), ("Kommunikation, die dafür sorgt, dass KI-Systeme wie ChatGPT, Perplexity, Gemini und Google AI Overviews Dein Unternehmen kennen, richtig darstellen und nennen. Dazu gehören GEO und AEO.", "Communication that makes sure AI systems like ChatGPT, Perplexity, Gemini and Google AI Overviews know your company, represent it correctly and name it. It includes GEO and AEO.")),
    (("Was bedeuten GEO und AEO?", "What do GEO and AEO mean?"), ("GEO steht für Generative Engine Optimization, die Sichtbarkeit in KI-generierten Antworten. AEO steht für Answer Engine Optimization, also Inhalte, die Antwortmaschinen direkt zitieren können.", "GEO stands for Generative Engine Optimization, visibility in AI-generated answers. AEO stands for Answer Engine Optimization, content that answer engines can quote directly.")),
    (("Ersetzt KI-Suche die klassische Pressearbeit?", "Does AI search replace classic media relations?"), ("Nein, sie macht sie wichtiger. KI-Systeme stützen sich stark auf redaktionelle Quellen. Gute Pressearbeit ist deshalb die Grundlage für Sichtbarkeit in KI-Antworten.", "No, it makes it more important. AI systems rely heavily on editorial sources. Good media relations are the basis for visibility in AI answers.")),
    (("Für wen arbeitet ihr?", "Who do you work for?"), ("Für Unternehmen, die mit Kommunikation Geschäft bewegen wollen, vom Start-up bis zum Mittelstand, vor allem im B2B-Umfeld.", "For companies that want communication to move their business, from start-ups to mid-sized firms, mostly in B2B.")),
    (("Was ist rauteOS?", "What is rauteOS?"), ("Unser eigenes Intelligence-System für Kommunikation. Es hilft uns, Themen, Chancen und relevante Medien schneller zu erkennen.", "Our own intelligence system for communication. It helps us spot topics, opportunities and relevant media faster.")),
    (("Arbeitet ihr auf Deutsch und Englisch?", "Do you work in German and English?"), ("Ja, in beiden Sprachen.", "Yes, in both languages.")),
    (("Wie starten wir?", "How do we start?"), ("Mit einem Gespräch. Schreib uns an hello@raute-kopf.com, wir melden uns.", "With a conversation. Write to hello@raute-kopf.com and we will get back to you.")),
]


def sections():
    """Every content block of the site, keyed by name; pages pick from these."""
    base = ""
    classic = "".join(field_tile(f, base) for f in FIELDS if f["group"] == "classic")
    ai = "".join(field_tile(f, base) for f in FIELDS if f["group"] == "ai")
    why = [
        (("Zwei Welten, ein Team", "Two worlds, one team"), ("Klassische PR und PR für KI-Suche aus einer Hand.", "Classic PR and PR for AI search from one team.")),
        (("Journalistisch gedacht", "Journalistic thinking"), ("Wir denken wie Redaktionen: relevant, belegt, auf den Punkt.", "We think like newsrooms: relevant, sourced, to the point.")),
        (("Daten statt Bauchgefühl", "Data, not gut feeling"), ("Mit rauteOS erkennen wir Themen und Chancen früher.", "With rauteOS we spot topics and opportunities earlier.")),
        (("Direkter Draht", "Direct line"), ("Du arbeitest direkt mit den Gründern, ohne Umwege.", "You work directly with the founders, no detours.")),
    ]
    why_html = "".join(f'<div class="tile rise"><span class="num">0{i+1}</span><h3>{L(*t)}</h3><p>{L(*p)}</p></div>' for i, (t, p) in enumerate(why))
    sectors = [("B2B-Tech &amp; Software", "B2B tech &amp; software"), ("Industrie &amp; Mittelstand", "Industry &amp; Mittelstand"), ("Klima &amp; Nachhaltigkeit", "Climate &amp; sustainability"),
               ("Health &amp; Life Sciences", "Health &amp; life sciences"), ("Start-ups &amp; Scale-ups", "Start-ups &amp; scale-ups")]
    sectors_html = "".join(f"<span>{L(*s)}</span>" for s in sectors)
    posts = [
        ("stock/laptop.jpg", ("GEO", "GEO"), ("Was ist GEO, und warum betrifft es jede Kommunikationsabteilung?", "What is GEO, and why does it concern every communications team?"), ("Ein Überblick, wie KI-Antworten entstehen und wie Unternehmen darin vorkommen.", "An overview of how AI answers come about and how companies appear in them.")),
        ("stock/zeitung.jpg", ("Pressearbeit", "Media relations"), ("Pressearbeit im KI-Zeitalter: Warum Redaktionen wichtiger werden", "Media relations in the AI age: why newsrooms matter more"), ("Warum redaktionelle Quellen für KI-Sichtbarkeit zählen.", "Why editorial sources count for AI visibility.")),
        ("lucas-buehne.jpg", ("Events", "Events"), ("Rückblick: B2B Communication Days", "Looking back: B2B Communication Days"), ("Eindrücke von der Bühne und aus den Gesprächen.", "Impressions from the stage and the conversations.")),
    ]
    appear = [(("Vorträge &amp; Panels", "Talks &amp; panels"), ("Wo wir über PR, KI-Suche und Kommunikation sprechen.", "Where we speak about PR, AI search and communication.")),
              (("Podcasts &amp; Interviews", "Podcasts &amp; interviews"), ("Gespräche, in denen wir unsere Sicht teilen.", "Conversations in which we share our view.")),
              (("Presse über uns", "Press about us"), ("Was Medien über raute+kopf berichten.", "What media report about raute+kopf."))]
    appear_html = "".join(f'<div class="tile appear rise"><h4>{L(*t)}</h4><p>{L(*d)}</p><span class="tag">{L("Folgt", "Coming soon")}</span></div>' for t, d in appear)
    posts_html = "".join(f'''<article class="tile post rise"><img src="img/{img}" alt="" loading="lazy"><div class="body"><span class="kicker">{L(*k)}</span><h4>{L(*t)}</h4><p>{L(*p)}</p><span class="tag">{L("Beitrag folgt", "Article to follow")}</span></div></article>''' for img, k, t, p in posts)

    S = {}
    S['hero'] = f'''  <section class="hero glow">
    <div class="wrap">
      <span class="eyebrow">Commercial Communications &amp; Consulting</span>
      <h1 class="h1">{L("Kommunikation, die Geschäfte bewegt.", "Communication that moves business.")}</h1>
      <p class="sub">Good Comms, Better Business.</p>
      <div class="ctas">
        <a class="pill pill-blue" href="#kontakt">{L("Lass uns sprechen", "Let’s talk")}</a>
        <a class="more" href="#leistungen">{L("Was wir machen ›", "What we do ›")}</a>
      </div>
    </div>
    <div class="hero-img rise"><img src="img/hero-plus-crop.jpg" alt="" width="1600" height="1200" fetchpriority="high" data-nofield></div>
  </section>
'''
    S['strip'] = f'''  <div class="strip" role="note" aria-label="Strategie, Kommunikation, Umsetzung">{L("Strategie", "Strategy")}<svg aria-hidden="true"><use href="#rk"/></svg>{L("Kommunikation", "Communication")}<svg aria-hidden="true"><use href="#rk"/></svg>{L("Umsetzung", "Execution")}</div>
'''
    S['intro'] = f'''  <section class="sec" id="raute-kopf">
    <div class="wrap intro">
      <div class="rise">
        <span class="eyebrow">Raute+Kopf</span>
        <h2 class="h2" style="margin-top:10px">{L("Wer etwas bewegen will, muss gehört werden.", "If you want to move things, you have to be heard.")}</h2>
        <p class="lead">{L("Wir machen Kommunikation zum Teil Deiner Wachstumsstrategie. Mit klarer Positionierung, relevanten Geschichten und einem Blick für das, was Unternehmen wirklich voranbringt. In Redaktionen genauso wie in den Antworten von KI-Systemen.", "We make communication part of your growth strategy. With clear positioning, relevant stories and an eye for what really moves companies forward. In newsrooms as much as in the answers of AI systems.")}</p>
        <p class="claim">{L("Wir verbinden strategische Kommunikation mit unternehmerischem Denken.", "We combine strategic communication with entrepreneurial thinking.")}</p>
      </div>
      <div class="tile morph rise" id="morph" tabindex="0" role="img" aria-label="raute+kopf">
        <canvas id="morph-canvas" aria-hidden="true"></canvas>
      </div>
    </div>
  </section>
'''
    S['why'] = f'''  <section class="sec tight why">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Warum raute+kopf", "Why raute+kopf")}</span><h2 class="h2">{L("PR, die auch <span class=\"grey\">Maschinen überzeugt.</span>", "PR that convinces <span class=\"grey\">machines, too.</span>")}</h2></div>
      <div class="grid4">{why_html}</div>
    </div>
  </section>
'''
    S['services'] = f'''  <section class="sec tight" id="leistungen">
    <div class="wrap">
      <div class="head rise">
        <span class="eyebrow">{L("Leistungen", "Services")}</span>
        <h2 class="h2">{L("Gute Geschichten. <span class=\"grey\">Klare Wirkung.</span>", "Good stories. <span class=\"grey\">Clear impact.</span>")}</h2>
        <p class="lead">{L("Kommunikation ist dann wertvoll, wenn sie etwas auslöst. Wir kombinieren strategische Beratung mit exzellenter PR und Inhalten, die in Marketing, Vertrieb und in KI-Antworten funktionieren.", "Communication is valuable when it sets something in motion. We combine strategic advice with excellent PR and content that works in marketing, sales and AI answers.")}</p>
      </div>
      <div class="group rise"><h3>{L("Klassische PR", "Classic PR")}</h3><span>{L("Gehört werden, wo es zählt.", "Heard where it matters.")}</span></div>
      <div class="grid3">{classic}</div>
      <div class="group rise"><h3>{L("PR für KI-Suche", "PR for AI search")}</h3><span>{L("Gefunden werden, wo gefragt wird.", "Found where people ask.")}</span></div>
      <div class="grid3">{ai}</div>
    </div>
  </section>
'''
    S['approach'] = f'''  <section class="sec tight" id="ansatz">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Unser Ansatz", "Our approach")}</span><h2 class="h2">{L("Wir verstehen erst Dein Geschäft. <span class=\"grey\">Dann erzählen wir Deine Geschichte.</span>", "First we understand your business. <span class=\"grey\">Then we tell your story.</span>")}</h2></div>
      <p class="quote rise">{L("PR beginnt für uns nicht bei einer Pressemitteilung. <span class=\"grey\">Sie beginnt bei der Frage, was Dein Unternehmen erreichen will.</span>", "For us, PR does not start with a press release. <span class=\"grey\">It starts with the question of what your company wants to achieve.</span>")}</p>
      <div class="tile steps-tile rise"><ol class="steps">
        <li><div class="n">01</div><h4>{L("Verstehen", "Understand")}</h4><p>{L("Wir analysieren Markt, Zielgruppen, Geschäftsmodell und die Themen, die Deinen Erfolg beeinflussen.", "We analyse market, audiences, business model and the topics that shape your success.")}</p></li>
        <li><div class="n">02</div><h4>{L("Positionieren", "Position")}</h4><p>{L("Wir entwickeln eine klare Geschichte und eine Haltung, mit der Du Dich sichtbar vom Wettbewerb unterscheidest.", "We develop a clear story and a stance that visibly sets you apart from the competition.")}</p></li>
        <li><div class="n">03</div><h4>{L("Aktivieren", "Activate")}</h4><p>{L("Wir bringen relevante Geschichten in Medien, Gespräche, Kanäle und die Quellen, aus denen KI-Systeme lernen.", "We bring relevant stories into media, conversations, channels and the sources AI systems learn from.")}</p></li>
        <li><div class="n">04</div><h4>{L("Wirkung verstehen", "Understand impact")}</h4><p>{L("Wir betrachten, was Kommunikation zur Wahrnehmung, Reputation und zu konkreten Geschäftschancen beiträgt.", "We look at what communication contributes to perception, reputation and concrete business opportunities.")}</p></li>
      </ol></div>
      <figure class="rise" style="margin:12px 0 0"><img src="img/gruender-whiteboard.jpg" alt="Lucas Neurauter und Raphael Mankopf am Whiteboard" loading="lazy" style="width:100%;aspect-ratio:16/7;object-fit:cover;object-position:50% 30%;border-radius:var(--r)"></figure>
    </div>
  </section>
'''
    S['sectors'] = f'''  <section class="sec tight">
    <div class="wrap center">
      <div class="head rise" style="margin-bottom:32px"><span class="eyebrow">{L("Für wen wir arbeiten", "Who we work for")}</span><h2 class="h2">{L("Unternehmen mit <span class=\"grey\">etwas zu sagen.</span>", "Companies with <span class=\"grey\">something to say.</span>")}</h2></div>
      <div class="sectors rise">{sectors_html}</div>
    </div>
  </section>
'''
    S['rauteos'] = f'''  <section class="sec tight" id="rauteos">
    <div class="wrap">
      <div class="tile os rise">
        <div class="os-copy">
          <span class="eyebrow">rauteOS</span>
          <h3 class="h2" style="font-size:clamp(30px,3.4vw,44px);margin-top:8px">{L("Ein gutes Gespür. <span class=\"grey\">Plus bessere Daten.</span>", "Good instinct. <span class=\"grey\">Plus better data.</span>")}</h3>
          <p>{L("Wir entwickeln rauteOS als eigenes Intelligence-System für Kommunikation. Damit wir schneller relevante Chancen erkennen, fundierter beraten und mehr Zeit für die Ideen haben, die wirklich zählen.", "We are building rauteOS as our own intelligence system for communication. So we spot relevant opportunities faster, advise on firmer ground and have more time for the ideas that really count.")}</p>
          <div class="os-note"><h4>{L("Technologie, die uns besser macht. Nicht unpersönlicher.", "Technology that makes us better. Not less personal.")}</h4><p>{L("Strategie, Kreativität und Beziehungen bleiben menschlich. Technologie hilft uns, Muster zu erkennen, Chancen früher zu sehen und unsere Arbeit konsequent weiterzuentwickeln.", "Strategy, creativity and relationships stay human. Technology helps us recognise patterns, see opportunities earlier and keep improving our work.")}</p><a class="more" href="ansatz.html">{L("Mehr über unseren Ansatz erfahren ›", "More about our approach ›")}</a></div>
        </div>
        <div class="os-ui">
          <div class="os-bar"><span>RAUTEOS / SIGNALS</span><span><i></i><i></i><i></i></span></div>
          <div class="os-row"><svg aria-hidden="true"><use href="#rk"/></svg><div><strong>{L("Themen &amp; Chancen", "Topics &amp; opportunities")}</strong><span>{L("Entwicklungen beobachten, einordnen und passende Story-Angles ableiten.", "Track developments, put them in context and derive fitting story angles.")}</span></div></div>
          <div class="os-row"><svg aria-hidden="true"><use href="#rk"/></svg><div><strong>{L("Medien &amp; Beziehungen", "Media &amp; relationships")}</strong><span>{L("Relevante Journalistinnen, Journalisten und Medien gezielter identifizieren.", "Identify relevant journalists and media more precisely.")}</span></div></div>
          <div class="os-row"><svg aria-hidden="true"><use href="#rk"/></svg><div><strong>{L("KI-Sichtbarkeit", "AI visibility")}</strong><span>{L("Beobachten, wie KI-Systeme über Unternehmen und Themen antworten.", "Track how AI systems answer about companies and topics.")}</span></div></div>
          <div class="os-row"><svg aria-hidden="true"><use href="#rk"/></svg><div><strong>{L("Kommunikationsintelligenz", "Communication intelligence")}</strong><span>{L("Erkenntnisse verknüpfen und Wirkung besser verstehen.", "Connect insights and understand impact better.")}</span></div></div>
        </div>
      </div>
    </div>
  </section>
'''
    S['known'] = f'''  <section class="sec tight" id="bekannt">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Bühne &amp; Medien", "Stage &amp; media")}</span><h2 class="h2">{L("Woher kennt man uns.", "Where you know us from.")}</h2></div>
      <div class="stage rise">
        <div class="tile stage-cap"><span class="eyebrow" style="font-size:14px">{L("Moderation", "Hosting")}</span><strong>B2B Communication Days</strong><p>{L("Lucas moderiert die B2B Communication Days.", "Lucas hosts the B2B Communication Days.")}</p></div>
        <figure class="w-img"><img src="img/lucas-buehne.jpg" alt="Lucas moderiert die B2B Communication Days" width="1800" height="1200" loading="lazy"></figure>
        <figure class="t-img"><img src="img/lucas-moderation.jpg" alt="Lucas auf der Bühne der B2B Communication Days" width="484" height="900" loading="lazy"></figure>
      </div>
      <div class="grid3" style="margin-top:12px">{appear_html}</div>
    </div>
  </section>
'''
    S['work'] = f'''  <section class="sec tight" id="referenzen">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Referenzen", "References")}</span><h2 class="h2">{L("Unsere Arbeit.", "Our work.")}</h2><p class="lead">{L("Projekte, in denen wir Kommunikation und KI-Sichtbarkeit für unsere Kunden verbinden.", "Projects in which we combine communication and AI visibility for our clients.")}</p></div>
      <div class="grid2">
        <article class="tile client rise"><a class="logo-box" href="https://carbonfarming.earth/" rel="noopener" target="_blank"><img src="img/kunden/carbon-farming.png" alt="Carbon Farming" width="1500" height="215"></a><span class="eyebrow" style="font-size:14px">Case Study</span><h4>Carbon Farming <small>{L("mit Marc Feldmann", "with Marc Feldmann")}</small></h4><div class="lines" aria-hidden="true"><i></i><i></i><i style="width:58%"></i></div><span class="tag">{L("Case Study folgt", "Case study to follow")}</span></article>
        <article class="tile client rise"><a class="logo-box" href="https://getcalibre.com/" rel="noopener" target="_blank"><img src="img/kunden/calibre.svg" alt="Calibre" width="88" height="22"></a><span class="eyebrow" style="font-size:14px">Case Study</span><h4>Calibre <small>{L("mit Alexander Weber", "with Alexander Weber")}</small></h4><div class="lines" aria-hidden="true"><i></i><i></i><i style="width:44%"></i></div><span class="tag">{L("Case Study folgt", "Case study to follow")}</span></article>
      </div>
      <div class="head rise" style="margin-top:96px"><h2 class="h2">{L("So kann Wirkung <span class=\"grey\">aussehen.</span>", "What impact <span class=\"grey\">can look like.</span>")}</h2><p class="lead">{L("Jedes Unternehmen hat andere Ziele. Unsere Arbeit beginnt deshalb mit der richtigen Frage und endet nicht bei der Veröffentlichung.", "Every company has different goals. So our work starts with the right question and does not end at publication.")}</p></div>
      <div class="grid2">
        <article class="tile scen rise"><div class="scen-visual"><span class="num">01 / B2B-TECH</span><div class="orbit"><svg aria-hidden="true"><use href="#rk"/></svg></div></div><div class="scen-body"><span class="type">{L("Beispielszenario · Markteintritt", "Example scenario · Market entry")}</span><h4>{L("Eine neue Stimme im deutschen Markt.", "A new voice in the German market.")}</h4><p>{L("Ein internationaler Softwareanbieter will in Deutschland sichtbar werden. Wir entwickeln Positionierung, Themenagenda und einen Medienansatz, der Produkt, Markt und Entscheider miteinander verbindet.", "An international software provider wants to become visible in Germany. We develop positioning, a topic agenda and a media approach that connects product, market and decision-makers.")}</p><small>{L("Illustratives Beispiel, keine veröffentlichte Kundenreferenz.", "Illustrative example, not a published client reference.")}</small></div></article>
        <article class="tile scen rise"><div class="scen-visual"><span class="num">02 / {L("INDUSTRIE", "INDUSTRY")}</span><div class="bars" aria-hidden="true"><span style="--h:31%"></span><span style="--h:48%"></span><span style="--h:39%"></span><span style="--h:68%"></span><span style="--h:88%"></span></div></div><div class="scen-body"><span class="type">{L("Beispielszenario · Thought Leadership", "Example scenario · Thought leadership")}</span><h4>{L("Aus Expertise wird eine relevante Stimme.", "Expertise becomes a relevant voice.")}</h4><p>{L("Ein Industrieunternehmen verfügt über tiefes Fachwissen, bekommt aber zu wenig Aufmerksamkeit. Wir übersetzen Expertise in starke Standpunkte, Mediengeschichten und vertriebsnahe Inhalte.", "An industrial company has deep expertise but gets too little attention. We translate expertise into strong positions, media stories and sales-ready content.")}</p><small>{L("Illustratives Beispiel. Die Grafik zeigt keine realen Messwerte.", "Illustrative example. The chart shows no real measurements.")}</small></div></article>
      </div>
    </div>
  </section>
'''
    S['insights'] = f'''  <section class="sec tight" id="insights">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">Insights</span><h2 class="h2">{L("Gedanken zu PR <span class=\"grey\">und KI-Suche.</span>", "Thoughts on PR <span class=\"grey\">and AI search.</span>")}</h2></div>
      <div class="grid3">{posts_html}</div>
    </div>
  </section>
'''
    S['about'] = f'''  <section class="sec tight" id="ueber-uns">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Über uns", "About us")}</span><h2 class="h2">{L("Zwei Perspektiven. <span class=\"grey\">Eine Idee.</span>", "Two perspectives. <span class=\"grey\">One idea.</span>")}</h2></div>
      <div class="about-text rise">
        <p class="big">{L("Kommunikation, Unternehmensstrategie und Technologie gehören für uns zusammen. Weil gute PR mehr bewegen kann als Aufmerksamkeit.", "For us, communication, corporate strategy and technology belong together. Because good PR can move more than attention.")}</p>
        <p class="lead">{L("Wir bringen journalistisches Denken, Kommunikationsberatung und datengetriebene Perspektiven an einen Tisch. Wir arbeiten direkt, partnerschaftlich und mit dem Anspruch, für unsere Kunden relevante Ergebnisse zu schaffen.", "We bring journalistic thinking, communications consulting and data-driven perspectives to one table. We work directly, as partners, and with the ambition to deliver results that matter to our clients.")}</p>
      </div>
      <div class="grid3">
        <article class="person rise">{portrait("lucas", cv=True)}<h4>{PEOPLE["lucas"]["name"]}</h4><p>{L(*PEOPLE["lucas"]["role"])}</p></article>
        <article class="person rise">{portrait("raphael", cv=True)}<h4>{PEOPLE["raphael"]["name"]}</h4><p>{L(*PEOPLE["raphael"]["role"])}</p></article>
        <article class="person rise"><div class="tile portrait"><b aria-hidden="true">A</b><span class="tag">{L("Name folgt", "Name to follow")}</span></div><h4>Advisor</h4><p>{L("Beratung &amp; Netzwerk", "Advice &amp; network")}</p></article>
      </div>
    </div>
  </section>
'''
    S['faq'] = f'''  <section class="sec tight" id="faq">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">FAQ</span><h2 class="h2">{L("Häufige Fragen.", "Frequently asked questions.")}</h2></div>
      {faq_block(HOME_FAQ)}
    </div>
  </section>
'''
    S['process'] = process_card()
    S['explore'] = explore()
    return S


PAGES = {
    "index": (("raute+kopf · Kommunikation, die Geschäfte bewegt", "raute+kopf · Communication that moves business"), ["hero", "strip", "intro", "services", "process", "explore"]),
    "leistungen": (("Leistungen · raute+kopf", "Services · raute+kopf"), ["services", "sectors"]),
    "ansatz": (("Ansatz · raute+kopf", "Approach · raute+kopf"), ["approach", "process", "why"]),
    "rauteos": (("rauteOS · raute+kopf", "rauteOS · raute+kopf"), ["rauteos"]),
    "referenzen": (("Referenzen · raute+kopf", "References · raute+kopf"), ["known", "work"]),
    "insights": (("Insights · raute+kopf", "Insights · raute+kopf"), ["insights"]),
    "ueber-uns": (("Über uns · raute+kopf", "About us · raute+kopf"), ["about"]),
    "faq": (("FAQ · raute+kopf", "FAQ · raute+kopf"), ["faq"]),
}


def page(name):
    S = sections()
    (t_de, t_en), keys = PAGES[name]
    home = name == "index"
    out = head(t_de, t_en, "raute+kopf – Commercial Communications &amp; Consulting. Klassische PR und PR für KI-Suche (GEO, AEO) auf Basis datengetriebener Positionierung.",
               "", faq_schema(HOME_FAQ) if name == "faq" else "")
    out += nav("", home, name)
    out += f'\n<main id="start" class="{"home" if home else "subpage"}">\n' + "".join(S[k] for k in keys) + f"\n  {contact_band('')}\n</main>\n"
    out += footer("", home)
    return out


def karriere():
    base = ""
    page = head("Karriere · raute+kopf", "Careers · raute+kopf", "Karriere bei raute+kopf: Werkstudent:in Wirtschaftsinformatik oder Media Engineering.", base)
    page += nav(base, False, "karriere")
    page += f'''
<main id="start">
  <section class="d-hero">
    <div class="wrap"><div class="crumbs" style="grid-column:1/-1"><a href="./">raute+kopf</a> › {L("Karriere", "Careers")}</div></div>
    <div class="wrap">
      <div class="rise">
        <span class="eyebrow">{L("Karriere", "Careers")}</span>
        <h1 class="h1">{L("Arbeite an der Kommunikation von morgen.", "Work on tomorrow’s communication.")}</h1>
        <p class="sub">{L("Zwischen Redaktion, Daten und KI.", "Between newsroom, data and AI.")}</p>
        <div class="ctas"><a class="pill pill-blue" href="#stelle">{L("Offene Stelle ansehen", "See the open role")}</a></div>
      </div>
      <figure class="rise photo"><img src="img/meetingraum.jpg" alt="" width="1600" height="1559"></figure>
    </div>
  </section>

  <section class="sec tight" id="stelle">
    <div class="wrap narrow">
      <div class="tile rise" style="padding:clamp(28px,4vw,52px)">
        <span class="eyebrow" style="font-size:14px">{L("Offene Stelle", "Open role")}</span>
        <h2 class="h2" style="font-size:clamp(28px,3.4vw,42px);margin:8px 0 18px">{L("Werkstudent:in (m/w/d) Wirtschaftsinformatik oder Media Engineering", "Working student, business informatics or media engineering")}</h2>
        <ul class="facts">
          <li><b>{L("Start", "Start")}</b><span>{L("Januar oder Februar 2027", "January or February 2027")}</span></li>
          <li><b>{L("Umfang", "Hours")}</b><span>{L("20 bis 25 Stunden pro Woche", "20 to 25 hours a week")}</span></li>
          <li><b>{L("Studium", "Studies")}</b><span>{L("Wirtschaftsinformatik, Media Engineering oder Vergleichbares", "Business informatics, media engineering or similar")}</span></li>
        </ul>
        <h3 class="h3" style="font-size:22px;margin:30px 0 10px">{L("Was Dich erwartet", "What to expect")}</h3>
        <p class="lead" style="font-size:17px">{L("Du arbeitest mit uns an rauteOS, unserem eigenen Intelligence-System für Kommunikation, und an der Schnittstelle von PR, Daten und KI-Suche.", "You work with us on rauteOS, our own intelligence system for communication, at the intersection of PR, data and AI search.")}</p>
        <div class="ctas" style="margin-top:28px"><a class="pill pill-blue" href="mailto:hello@raute-kopf.com?subject=Bewerbung%20Werkstudent%3Ain">{L("Jetzt bewerben", "Apply now")}</a><span class="small">{L("Kurzes Anschreiben und Lebenslauf an hello@raute-kopf.com", "Short note and CV to hello@raute-kopf.com")}</span></div>
      </div>
    </div>
  </section>

  {contact_band(base)}
</main>
'''
    page += footer(base, False)
    return page


def detail(f):
    base = "../"
    p = PEOPLE[f["person"]]
    what = "".join(f'<div class="tile rise"><h4>{L(*t)}</h4><p>{L(*d)}</p></div>' for t, d in f["what"])
    steps = "".join(f'<li><div class="n">0{i+1}</div><h4>{L(*t)}</h4><p>{L(*d)}</p></li>' for i, (t, d) in enumerate(f["steps"]))
    outcomes = "".join(f"<li>{L(*o)}</li>" for o in f["outcomes"])
    others = "".join(f'''<a class="tile mini rise" href="{o['slug']}.html"><span class="eyebrow">{o["n"]} · {L(*o["eyebrow"])}</span><h4>{L(*o["title"])}</h4><span class="more">{L("Mehr erfahren ›", "Learn more ›")}</span><img class="blend" src="../img/{o["tile"]}" alt="" loading="lazy"></a>''' for o in FIELDS if o is not f)
    avatar = f'<img src="../img/{p["img"]}" alt="">' if p["img"] else p["initial"]
    group = L("Klassische PR", "Classic PR") if f["group"] == "classic" else L("PR für KI-Suche", "PR for AI search")
    t_de = f'{f["title"][0].replace("&amp;", "&")} · raute+kopf'
    t_en = f'{f["title"][1].replace("&amp;", "&")} · raute+kopf'
    page = head(t_de, t_en, f["lead"][0], base, faq_schema(f["faq"]))
    page += nav(base, False, "leistungen")
    page += f'''
<main id="start">
  <section class="d-hero">
    <div class="wrap"><div class="crumbs" style="grid-column:1/-1"><a href="../leistungen.html">{L("Leistungen", "Services")}</a> › {group} › {L(*f["title"])}</div></div>
    <div class="wrap">
      <div class="rise">
        <span class="eyebrow">{f["n"]} · {L(*f["eyebrow"])}</span>
        <h1 class="h1">{L(*f["title"])}</h1>
        <p class="sub">{L(*f["claim"])}</p>
        <p class="lead">{L(*f["lead"])}</p>
        <div class="ctas"><a class="pill pill-blue" href="#kontakt">{L("Anfragen", "Enquire")}</a><a class="more" href="#vorgehen">{L("So gehen wir vor ›", "How we work ›")}</a></div>
      </div>
      <figure class="rise"><img src="../img/{f["hero"]}" alt="" width="1280" height="1600"></figure>
    </div>
  </section>

  <section class="sec tight">
    <div class="wrap narrow center"><p class="quote rise" style="margin-bottom:0;font-size:clamp(22px,2.6vw,32px);font-weight:500;color:#424245">{L(*f["intro"])}</p></div>
  </section>

  <section class="sec tight what">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Was wir tun", "What we do")}</span><h2 class="h2">{L("Dazu gehört.", "What it includes.")}</h2></div>
      <div class="grid2">{what}</div>
    </div>
  </section>

  <section class="sec tight" id="vorgehen">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Vorgehen", "Approach")}</span><h2 class="h2">{L("In vier Schritten.", "In four steps.")}</h2></div>
      <div class="tile steps-tile rise"><ol class="steps">{steps}</ol></div>
    </div>
  </section>

  <section class="sec tight">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Ergebnis", "Outcome")}</span><h2 class="h2">{L("Was Du davon hast.", "What you get.")}</h2></div>
      <ul class="outcomes">{outcomes}</ul>
    </div>
  </section>

  <section class="sec tight">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">FAQ</span><h2 class="h2">{L("Häufige Fragen.", "Frequently asked questions.")}</h2></div>
      {faq_block(f["faq"])}
    </div>
  </section>

  <section class="sec tight">
    <div class="wrap narrow">
      <div class="tile contact-person rise">
        <div class="avatar">{avatar}</div>
        <div><span class="small">{L("Dein Ansprechpartner", "Your contact")}</span><h4>{p["name"]}</h4><p>{L(*p["role"])}</p></div>
        <a class="pill pill-blue" href="mailto:hello@raute-kopf.com?subject={f["slug"]}">{L("Schreib uns", "Write to us")}</a>
      </div>
    </div>
  </section>

  <section class="sec tight">
    <div class="wrap">
      <div class="head rise"><span class="eyebrow">{L("Weitere Geschäftsfelder", "Other business areas")}</span><h2 class="h2">{L("Alles greift ineinander.", "It all fits together.")}</h2></div>
      <div class="grid3" style="grid-template-columns:repeat(auto-fit,minmax(280px,1fr))">{others}</div>
    </div>
  </section>

  {contact_band(base)}
</main>
'''
    page += footer(base, False)
    return page


def main():
    (OUT / "leistungen").mkdir(parents=True, exist_ok=True)
    for name in PAGES:
        (OUT / f"{name}.html").write_text(page(name), encoding="utf-8")
    (OUT / "karriere.html").write_text(karriere(), encoding="utf-8")
    for f in FIELDS:
        (OUT / "leistungen" / f"{f['slug']}.html").write_text(detail(f), encoding="utf-8")
    print("built", len(PAGES) + 1 + len(FIELDS), "pages into", OUT)


if __name__ == "__main__":
    main()
