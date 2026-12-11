import streamlit as st

from app.ui.components import render_brand

_HERO_VISUAL = """
<div class="mb-visual-frame">
  <svg class="mb-hero-visual" viewBox="0 0 1120 390" role="img"
    aria-labelledby="mb-visual-title mb-visual-desc"
    xmlns="http://www.w3.org/2000/svg">
    <title id="mb-visual-title">A conversation becoming connected knowledge</title>
    <desc id="mb-visual-desc">A quiet waveform resolves into linked decision,
      evidence, and action nodes.</desc>
    <defs>
      <linearGradient id="mb-line" x1="0" x2="1">
        <stop offset="0" stop-color="#818CF8" stop-opacity=".04"/>
        <stop offset=".52" stop-color="#A5B4FC" stop-opacity=".8"/>
        <stop offset="1" stop-color="#818CF8" stop-opacity=".16"/>
      </linearGradient>
      <radialGradient id="mb-core">
        <stop offset="0" stop-color="#A5B4FC" stop-opacity=".2"/>
        <stop offset="1" stop-color="#818CF8" stop-opacity="0"/>
      </radialGradient>
    </defs>
    <path d="M75 199h126l15-24 19 49 24-79 22 107 21-74 19 42 17-21h82"
      fill="none" stroke="url(#mb-line)" stroke-width="2"
      stroke-linecap="round" stroke-linejoin="round"/>
    <path d="M391 199c63 0 71-71 134-71s68 143 135 143 66-72 129-72h253"
      fill="none" stroke="url(#mb-line)" stroke-width="1.5"/>
    <path d="M391 199c61 0 78 76 134 76s70-132 135-132 73 56 129 56"
      fill="none" stroke="#818CF8" stroke-opacity=".22" stroke-width="1"/>
    <circle cx="526" cy="128" r="52" fill="url(#mb-core)"/>
    <circle cx="526" cy="128" r="5" fill="#A5B4FC"/>
    <circle cx="660" cy="271" r="5" fill="#A5B4FC"/>
    <circle cx="789" cy="199" r="6" fill="#C7D2FE"/>
    <circle cx="391" cy="199" r="4" fill="#818CF8"/>
    <circle cx="921" cy="199" r="4" fill="#818CF8"/>
    <g fill="#A1A1AA" fill-opacity=".7">
      <circle cx="86" cy="137" r="2"/><circle cx="123" cy="255" r="2"/>
      <circle cx="318" cy="105" r="2"/><circle cx="714" cy="103" r="2"/>
      <circle cx="1010" cy="137" r="2"/><circle cx="1048" cy="251" r="2"/>
    </g>
    <g fill="none" stroke="currentColor" stroke-opacity=".3" stroke-width="1">
      <path d="M526 128v-52h50"/><path d="M660 271v44h54"/>
      <path d="M789 199v-53h46"/><path d="M921 199v54h39"/>
    </g>
    <g fill="none" stroke="#A5B4FC" stroke-opacity=".25">
      <circle cx="526" cy="128" r="16"/><circle cx="660" cy="271" r="16"/>
      <circle cx="789" cy="199" r="24"/><circle cx="789" cy="199" r="36"/>
    </g>
    <g class="mb-node-label" fill="currentColor" font-size="13" font-family="sans-serif">
      <text x="585" y="80">Evidence</text><text x="724" y="319">Decision</text>
      <text x="845" y="150">Context</text><text x="970" y="257">Action</text>
    </g>
    <g fill="#71717A">
      <circle cx="576" cy="76" r="2.5"/><circle cx="714" cy="315" r="2.5"/>
      <circle cx="835" cy="146" r="2.5"/><circle cx="960" cy="253" r="2.5"/>
    </g>
  </svg>
  <div class="mb-visual-label mb-visual-label-left">CONVERSATION</div>
  <div class="mb-visual-label mb-visual-label-center">CONTEXT</div>
  <div class="mb-visual-label mb-visual-label-right">CONNECTED KNOWLEDGE</div>
</div>
"""

_SAMPLE = {
    "Summary": (
        "The team agreed to hold the Marzipan release in staging until the "
        "security checklist is approved."
    ),
    "Decisions": (
        "Keep the first release in staging. Revisit production timing after "
        "the security review."
    ),
    "Actions": (
        "Asha — share the security checklist — Friday\n\n"
        "Review release notes — Unassigned — No deadline specified"
    ),
    "Ask": (
        "Q: What must happen before the release moves forward?\n\n"
        "A: The security checklist must be approved.\n"
        "Source: Synthetic release-planning transcript"
    ),
}


def _render_header(pages, theme: str, toggle_theme) -> None:
    with st.container(key="landing-header"):
        brand, nav, actions = st.columns(
            [1.2, 2, 2.1],
            vertical_alignment="center",
        )
        with brand:
            render_brand()
        with nav:
            st.markdown(
                '<nav class="mb-nav" aria-label="Main navigation">'
                '<a target="_self" href="#product">Product</a><a target="_self" href="#how-it-works">How it works</a>'
                '<a target="_self" href="#about">About</a></nav>', unsafe_allow_html=True
            )
        with actions:
            with st.container(key="landing-header-actions"):
                left, middle, right = st.columns([1, 1.1, 1.3])
                with left:
                    if st.button(
                        "Light" if theme == "dark" else "Dark",
                        key="landing-theme-toggle",
                        help="Switch color theme",
                    ):
                        toggle_theme()
                with middle:
                    st.page_link(pages["login"], label="Sign in", icon="")
                with right:
                    if st.button(
                        "Try MeetBrain",
                        type="primary",
                        key="landing-try-demo",
                        help="Open the isolated synthetic recruiter demo",
                    ):
                        toggle_demo = pages.get("start_demo")
                        if toggle_demo:
                            toggle_demo()


def _render_sample_demo() -> None:
    st.markdown('<div id="demo"></div>', unsafe_allow_html=True)
    st.markdown('<p class="mb-eyebrow">A SMALL, SYNTHETIC PREVIEW</p>', unsafe_allow_html=True)
    st.markdown("## From conversation to something you can use")
    st.markdown(
        "Explore a sample readout. This preview is pre-written synthetic content; "
        "it does not submit a transcript or call an AI provider."
    )
    with st.container(border=True):
        tab = st.radio(
            "Sample report section",
            list(_SAMPLE),
            horizontal=True,
            label_visibility="collapsed",
            key="landing-demo-section",
        )
        st.caption("SAMPLE MEETING · PRODUCT RELEASE PLANNING")
        st.markdown(f"### {tab}")
        st.text(_SAMPLE[tab])
        st.caption("Synthetic sample · illustrative only")


def render_landing(pages, theme: str, toggle_theme) -> None:
    _render_header(pages, theme, toggle_theme)

    st.markdown(
        """
        <section class="mb-hero">
          <p class="mb-eyebrow">A clearer memory for work</p>
          <h1>Meetings end.<br><span class="mb-hero-accent">Knowledge shouldn't.</span></h1>
          <p class="mb-hero-subtitle">Your conversations, decisions and
            commitments. Connected by intelligence.</p>
        </section>
        """,
        unsafe_allow_html=True,
    )
    with st.container(key="hero-actions"):
        _, primary, secondary, _ = st.columns([1, 1.4, 1.6, 1])
        with primary:
            if st.button("Try the recruiter demo", type="primary", key="hero-demo", use_container_width=True):
                pages["start_demo"]()
            st.markdown('<p class="mb-demo-note">No account required</p>', unsafe_allow_html=True)
        with secondary:
            st.page_link(pages["signup"], label="Create a private workspace", use_container_width=True)
        st.caption("Portfolio demonstration · Use synthetic or non-confidential transcripts")
    st.markdown(_HERO_VISUAL, unsafe_allow_html=True)

    st.markdown('<div class="mb-section-rule" id="product"></div>', unsafe_allow_html=True)
    left, right = st.columns([1, 1.25], gap="large")
    with left:
        st.markdown('<p class="mb-eyebrow">THE PROBLEM</p>', unsafe_allow_html=True)
        st.markdown("## Good conversations shouldn't disappear.")
    with right:
        st.markdown(
            "Decisions fade into long transcripts. Follow-through gets scattered. "
            "The context behind a choice becomes difficult to find. MeetBrain turns "
            "a transcript into a readable record your team can return to."
        )

    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    left, right = st.columns([1, 1.25], gap="large")
    with left:
        st.markdown('<p class="mb-eyebrow">MEETING INTELLIGENCE</p>', unsafe_allow_html=True)
        st.markdown("## Keep the why with the what.")
    with right:
        st.markdown(
            "Review a concise summary alongside decisions, action items, owners, "
            "deadlines, open questions and their supporting transcript evidence. "
            "Unknown details stay unknown; they are not filled in."
        )

    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    left, right = st.columns([1, 1.25], gap="large")
    with left:
        st.markdown('<p class="mb-eyebrow">A MEMORY YOU CAN ASK</p>', unsafe_allow_html=True)
        st.markdown("## Find the answer. Follow it to the source.")
    with right:
        st.markdown(
            "Ask questions across meetings in your workspace. When relevant evidence "
            "is found, the answer links back to the retrieved transcript excerpt. "
            "When evidence is missing, MeetBrain says so."
        )

    st.markdown('<div id="how-it-works"></div>', unsafe_allow_html=True)
    st.markdown('<div class="mb-section-rule"></div>', unsafe_allow_html=True)
    st.markdown('<p class="mb-eyebrow">HOW IT WORKS</p>', unsafe_allow_html=True)
    st.markdown("## A simple path from words to follow-through")
    steps = st.columns(3, gap="large")
    for column, number, title, copy in zip(
        steps,
        ("01", "02", "03"),
        ("Bring a transcript", "Review the readout", "Ask what came before"),
        (
            "Paste a transcript into your private workspace.",
            "Read the structured report and inspect its source evidence.",
            "Search authorized meeting history and follow citations to context.",
        ),
    ):
        with column:
            st.markdown(f'<p class="mb-step-number">{number}</p>', unsafe_allow_html=True)
            st.markdown(f"### {title}")
            st.markdown(copy)

    _render_sample_demo()

    st.markdown('<div class="mb-section-rule" id="about"></div>', unsafe_allow_html=True)
    left, right = st.columns([1, 1.25], gap="large")
    with left:
        st.markdown('<p class="mb-eyebrow">BUILT FOR TRACEABILITY</p>', unsafe_allow_html=True)
        st.markdown("## Useful answers should show their work.")
    with right:
        st.markdown(
            "MeetBrain uses Pydantic-validated structured extraction, strict JSON "
            "Schema output for supported Groq models, account-scoped SQLite storage, "
            "and lexical retrieval with source citations. It is a portfolio demo—not "
            "a compliance-certified service or durable records system."
        )

    st.info(
        "**A note on privacy and persistence.** Use synthetic or non-confidential "
        "transcripts. Streamlit Community Cloud storage may not persist across "
        "restarts. Daily usage limits apply. The demo creates a separate sample "
        "workspace and does not require registration."
    )

    st.markdown('<div class="mb-section-rule" id="faq"></div>', unsafe_allow_html=True)
    st.markdown('<p class="mb-eyebrow">QUESTIONS</p>', unsafe_allow_html=True)
    st.markdown("## Before you try it")
    faqs = (
        (
            "Is the recruiter demo live AI?",
            "The sample preview on this page is static synthetic content. The "
            "recruiter workspace is isolated; whether its analysis uses a provider "
            "depends on configured credentials and usage limits.",
        ),
        (
            "Should I upload confidential meetings?",
            "No. This is a portfolio demonstration. Use synthetic or "
            "non-confidential transcripts.",
        ),
        (
            "Will my meeting history always be available?",
            "No persistence guarantee is made for Streamlit Community Cloud's "
            "local filesystem. Data and usage counters may be lost on restart.",
        ),
    )
    for question, answer in faqs:
        with st.expander(question):
            st.write(answer)

    st.markdown('<div class="mb-landing-cta"></div>', unsafe_allow_html=True)
    st.markdown("### Keep the context that matters.")
    if st.button("Start with the recruiter demo", type="primary", key="footer-demo"):
        pages["start_demo"]()
    st.page_link(pages["login"], label="Already have a workspace? Sign in")
    st.markdown(
        '<footer class="mb-footer"><span>MeetBrain AI</span>'
        "<span>Portfolio demonstration · Synthetic data recommended</span></footer>",
        unsafe_allow_html=True,
    )
