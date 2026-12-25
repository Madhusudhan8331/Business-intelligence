from __future__ import annotations

import html
import re

import streamlit as st


_GLOBAL_STYLES = """
<style>
html { scroll-behavior: smooth; }
.iq-atmosphere {
  position: fixed;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  pointer-events: none;
  opacity: .18;
  mix-blend-mode: screen;
}
.iq-orb {
  position: absolute;
  width: clamp(220px, 34vw, 560px);
  aspect-ratio: 1;
  border-radius: 50%;
  filter: blur(88px);
  animation: iq-float 22s ease-in-out infinite alternate;
  will-change: transform;
}
.iq-orb-blue {
  left: -12%;
  top: 8%;
  background: radial-gradient(circle, rgba(59,130,246,.7), rgba(59,130,246,0) 70%);
}
.iq-orb-violet {
  right: -14%;
  top: 18%;
  background: radial-gradient(circle, rgba(139,92,246,.66), rgba(139,92,246,0) 70%);
  animation-delay: -7s;
}
.iq-orb-cyan {
  left: 34%;
  bottom: -34%;
  background: radial-gradient(circle, rgba(6,182,212,.56), rgba(6,182,212,0) 70%);
  animation-delay: -13s;
}
.iq-atmosphere::before {
  content: "";
  position: absolute;
  inset: 0;
  background-image:
    radial-gradient(rgba(226,232,240,.12) .7px, transparent .7px),
    linear-gradient(120deg, transparent 38%, rgba(147,51,234,.08) 50%, transparent 62%);
  background-size: 34px 34px, 100% 100%;
  mask-image: radial-gradient(ellipse at 50% 45%, #000 8%, transparent 76%);
}
.iq-atmosphere::after {
  content: "";
  position: absolute;
  inset: -20%;
  background: conic-gradient(from 130deg at 50% 50%, transparent 0 34%, rgba(59,130,246,.08) 43%, transparent 52% 100%);
  animation: iq-sheen 36s linear infinite;
}
@keyframes iq-float {
  from { transform: translate3d(-2%, -1%, 0) scale(.92); }
  to { transform: translate3d(5%, 6%, 0) scale(1.08); }
}
@keyframes iq-sheen { to { transform: rotate(360deg); } }
.iq-page-hero {
  isolation: isolate;
  position: relative;
  overflow: hidden;
  margin: 0 0 1.1rem;
  padding: clamp(1.35rem, 3vw, 2.2rem);
  border: 1px solid rgba(148,163,184,.2);
  border-radius: 24px;
  background:
    radial-gradient(ellipse at 90% 15%, rgba(139,92,246,.18), transparent 40%),
    linear-gradient(120deg, rgba(17,26,46,.92), rgba(27,41,64,.77) 56%, rgba(16,23,42,.9));
  box-shadow: 0 20px 55px rgba(2,6,23,.24), inset 0 1px rgba(255,255,255,.05);
  backdrop-filter: blur(18px);
}
.iq-page-hero::after {
  content: "";
  position: absolute;
  z-index: -1;
  width: 18rem;
  height: 18rem;
  right: -7rem;
  bottom: -13rem;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(6,182,212,.22), transparent 70%);
  filter: blur(12px);
}
.iq-eyebrow {
  margin: 0 0 .65rem;
  color: #A8B3C7;
  font-size: .73rem;
  font-weight: 700;
  letter-spacing: .14em;
  text-transform: uppercase;
}
.iq-eyebrow::before {
  content: "";
  display: inline-block;
  width: .48rem;
  height: .48rem;
  margin: 0 .55rem .02rem 0;
  border-radius: 50%;
  background: linear-gradient(135deg, #06B6D4, #8B5CF6);
  box-shadow: 0 0 14px rgba(6,182,212,.6);
}
.iq-page-hero h1 {
  max-width: 20ch;
  margin: 0;
  color: #FFFFFF;
  font-size: clamp(1.8rem, 4vw, 3.15rem);
  font-weight: 750;
  line-height: 1.08;
  letter-spacing: -.045em;
  text-wrap: balance;
}
.iq-page-hero p.iq-description {
  max-width: 76ch;
  margin: .85rem 0 0;
  color: #C4CDDC;
  font-size: clamp(.94rem, 1.5vw, 1.08rem);
  line-height: 1.65;
}
.iq-page-footer {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  gap: .55rem 1rem;
  margin-top: 2rem;
  padding: 1rem .15rem .25rem;
  border-top: 1px solid rgba(148,163,184,.17);
  color: #8492A6;
  font-size: .78rem;
}
.iq-page-footer strong {
  color: #CBD5E1;
  letter-spacing: .04em;
}
.st-key-home_start_analyzing button,
.st-key-analyze_run button,
.st-key-dashboard_export button,
.st-key-export_download button,
.st-key-export_select_pdf button,
.st-key-export_select_xlsx button,
.st-key-export_select_csv button,
.st-key-export_select_pptx button,
.st-key-export_select_docx button,
.st-key-export_select_json button {
  border: 1px solid rgba(129,140,248,.42);
  background: linear-gradient(112deg, #2563EB, #7C3AED 62%, #9333EA);
  color: #FFFFFF;
  box-shadow: 0 8px 26px rgba(59,130,246,.19);
  transition: transform .18s ease, box-shadow .18s ease, filter .18s ease;
}
.st-key-home_start_analyzing button:hover,
.st-key-analyze_run button:hover,
.st-key-dashboard_export button:hover,
.st-key-export_download button:hover,
.st-key-export_select_pdf button:hover,
.st-key-export_select_xlsx button:hover,
.st-key-export_select_csv button:hover,
.st-key-export_select_pptx button:hover,
.st-key-export_select_docx button:hover,
.st-key-export_select_json button:hover {
  transform: translateY(-2px);
  filter: brightness(1.08);
  box-shadow: 0 12px 32px rgba(59,130,246,.28);
}
.st-key-home_start_analyzing button:focus-visible,
.st-key-analyze_run button:focus-visible,
.st-key-dashboard_export button:focus-visible,
.st-key-export_download button:focus-visible {
  outline: 2px solid #06B6D4;
  outline-offset: 3px;
}
@media (prefers-reduced-motion: reduce) {
  html { scroll-behavior: auto; }
  .iq-atmosphere *, .iq-page-hero *, button {
    animation: none !important;
    scroll-behavior: auto !important;
    transition-duration: .01ms !important;
  }
}
@media (max-width: 640px) {
  .iq-page-hero { border-radius: 18px; }
  .iq-page-footer { flex-direction: column; }
}
</style>
<div class="iq-atmosphere" aria-hidden="true">
  <div class="iq-orb iq-orb-blue"></div>
  <div class="iq-orb iq-orb-violet"></div>
  <div class="iq-orb iq-orb-cyan"></div>
</div>
"""


_NAVIGATION_GLASS_STYLES = """
<style>
@keyframes iq-nav-reflection {
  to { background-position: center, 100% 0; }
}
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])) {
  position: relative;
  isolation: isolate;
  transition:
    transform 300ms cubic-bezier(.2,.8,.2,1),
    background-color 300ms ease,
    box-shadow 300ms ease,
    backdrop-filter 300ms ease;
  -webkit-backdrop-filter: blur(0);
}
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])) > * {
  position: relative;
  z-index: 1;
}
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"]))::before {
  content: "";
  position: absolute;
  z-index: 0;
  inset: 0;
  border-radius: inherit;
  background:
    radial-gradient(
      130px circle at var(--iq-nav-mouse-x, 50%) var(--iq-nav-mouse-y, 50%),
      rgba(255,255,255,.13),
      transparent 72%
    ),
    linear-gradient(
      112deg,
      transparent 34%,
      rgba(255,255,255,.075) 49%,
      transparent 64%
    );
  background-size: auto, 230% 100%;
  background-position: center, -100% 0;
  opacity: 0;
  pointer-events: none;
  transition: opacity 300ms ease;
}
nav[aria-label="App pages"] a[aria-current="page"] {
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
  box-shadow:
    inset 0 0 0 1px rgba(59,130,246,.2),
    0 4px 14px rgba(59,130,246,.12);
}
nav[aria-label="App pages"] a[aria-current="page"]::before {
  opacity: .24;
}
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])):hover,
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])):focus-visible {
  z-index: 2;
  transform:
    translate3d(var(--iq-nav-magnet-x, 0px), var(--iq-nav-magnet-y, 0px), 0)
    scale(1.03);
  background-color: rgba(59,130,246,.1);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
  box-shadow:
    inset 0 0 0 1px rgba(6,182,212,.42),
    0 0 0 1px rgba(59,130,246,.12),
    0 7px 20px rgba(59,130,246,.19),
    0 0 18px rgba(139,92,246,.12);
}
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])):hover::before,
:is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])):focus-visible::before {
  opacity: 1;
  animation: iq-nav-reflection 850ms ease-out both;
}
nav[aria-label="App pages"] a[aria-current="page"]:hover,
nav[aria-label="App pages"] a[aria-current="page"]:focus-visible {
  box-shadow:
    inset 0 0 0 1px rgba(6,182,212,.52),
    0 0 0 1px rgba(59,130,246,.16),
    0 8px 22px rgba(59,130,246,.24),
    0 0 20px rgba(139,92,246,.15);
}
@media (hover: none) {
  :is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])):hover {
    transform: none;
  }
  :is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])):active {
    background-color: rgba(59,130,246,.1);
    box-shadow: inset 0 0 0 1px rgba(6,182,212,.35);
  }
}
@media (prefers-reduced-motion: reduce) {
  :is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])) {
    transform: none !important;
    transition: none !important;
  }
  :is(nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"]))::before {
    animation: none !important;
    transition: none !important;
  }
}
</style>
"""


_NAVIGATION_POINTER_SCRIPT = """
<script>
(() => {
  if (window.__insightIQNavGlassBound) return;
  window.__insightIQNavGlassBound = true;

  const selector = 'nav[aria-label="App pages"] a, header button:not([aria-label="Main menu"])';
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  let latestPointer = null;
  let frameRequested = false;

  document.addEventListener("pointermove", (event) => {
    if (reducedMotion.matches || event.pointerType === "touch" || !(event.target instanceof Element)) return;
    const item = event.target.closest(selector);
    if (!item) return;

    latestPointer = { item, x: event.clientX, y: event.clientY };
    if (frameRequested) return;
    frameRequested = true;

    requestAnimationFrame(() => {
      frameRequested = false;
      if (!latestPointer) return;
      const { item: target, x, y } = latestPointer;
      const bounds = target.getBoundingClientRect();
      const width = Math.max(bounds.width, 1);
      const height = Math.max(bounds.height, 1);
      const localX = Math.max(0, Math.min(width, x - bounds.left));
      const localY = Math.max(0, Math.min(height, y - bounds.top));
      const normalizedX = localX / width;
      const normalizedY = localY / height;

      target.style.setProperty("--iq-nav-mouse-x", `${normalizedX * 100}%`);
      target.style.setProperty("--iq-nav-mouse-y", `${normalizedY * 100}%`);
      target.style.setProperty("--iq-nav-magnet-x", `${(normalizedX - .5) * 5}px`);
      target.style.setProperty("--iq-nav-magnet-y", `${(normalizedY - .5) * 3}px`);
    });
  }, { passive: true });

  document.addEventListener("pointerout", (event) => {
    if (!(event.target instanceof Element)) return;
    const item = event.target.closest(selector);
    if (!item || item.contains(event.relatedTarget)) return;
    if (latestPointer && latestPointer.item === item) latestPointer = null;
    item.style.setProperty("--iq-nav-mouse-x", "50%");
    item.style.setProperty("--iq-nav-mouse-y", "50%");
    item.style.setProperty("--iq-nav-magnet-x", "0px");
    item.style.setProperty("--iq-nav-magnet-y", "0px");
  }, { passive: true });
})();
</script>
"""


_DASHBOARD_STYLES = """
<style>
@keyframes iq-dashboard-orb-drift {
  0% { transform: translate3d(-1%, -1%, 0) scale(.96); }
  50% { transform: translate3d(1.5%, 1%, 0) scale(1.02); }
  100% { transform: translate3d(2%, 2%, 0) scale(1.04); }
}
.iq-atmosphere {
  opacity: .075 !important;
}
.iq-atmosphere::before,
.iq-atmosphere::after {
  display: none !important;
}
.iq-orb {
  width: clamp(300px, 42vw, 680px);
  filter: blur(120px);
  animation: iq-dashboard-orb-drift 84s ease-in-out infinite alternate !important;
}
.iq-orb-blue {
  left: -18%;
  top: 5%;
}
.iq-orb-violet {
  right: -20%;
  top: 16%;
  animation-delay: -42s !important;
}
.iq-orb-cyan {
  display: none;
}
.iq-page-hero {
  margin-bottom: .45rem;
  padding: .75rem 1rem;
  border: 0;
  border-radius: 0;
  background: transparent;
  box-shadow: none;
  backdrop-filter: none;
}
.iq-page-hero::after {
  display: none;
}
.iq-page-hero h1 {
  max-width: none;
  font-size: clamp(1.45rem, 2.2vw, 1.9rem);
  line-height: 1.2;
  letter-spacing: -.025em;
}
.st-key-dashboard_performance_pulse,
.st-key-dashboard_primary_comparison,
.st-key-dashboard_dataset_snapshot,
.st-key-dashboard_contributors,
.st-key-dashboard_contribution_breakdown,
.st-key-dashboard_measure_trend,
.st-key-dashboard_financial_trends,
.st-key-dashboard_customer_activity,
.st-key-dashboard_correlation_heatmap,
.st-key-dashboard_anomaly_screening,
.st-key-dashboard_descriptive_stats,
.st-key-dashboard_compare_measures_card,
.st-key-dashboard_compare_matrix,
.st-key-dashboard_compare_scatter,
.st-key-dashboard_compare_spread,
.st-key-dashboard_compare_trends {
  position: relative;
  isolation: isolate;
  overflow: hidden;
  border: 1px solid rgba(105, 131, 171, .26) !important;
  border-radius: 25px !important;
  background: #111A30 !important;
  box-shadow: inset 0 1px 0 rgba(255,255,255,.035), 0 12px 28px rgba(2,6,23,.17) !important;
  transition: none !important;
}
.st-key-dashboard_performance_pulse::after,
.st-key-dashboard_primary_comparison::after,
.st-key-dashboard_dataset_snapshot::after,
.st-key-dashboard_contributors::after,
.st-key-dashboard_contribution_breakdown::after,
.st-key-dashboard_measure_trend::after,
.st-key-dashboard_financial_trends::after,
.st-key-dashboard_customer_activity::after,
.st-key-dashboard_correlation_heatmap::after,
.st-key-dashboard_anomaly_screening::after,
.st-key-dashboard_descriptive_stats::after,
.st-key-dashboard_compare_measures_card::after,
.st-key-dashboard_compare_matrix::after,
.st-key-dashboard_compare_scatter::after,
.st-key-dashboard_compare_spread::after,
.st-key-dashboard_compare_trends::after {
  content: "";
  position: absolute;
  z-index: 1;
  top: 0;
  left: 1.4rem;
  right: 1.4rem;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(59,130,246,.55), rgba(6,182,212,.65), transparent);
  pointer-events: none;
}
@media (prefers-reduced-motion: reduce) {
  .iq-orb { animation: none !important; }
}
@media (max-width: 640px) {
  .st-key-dashboard_performance_pulse,
  .st-key-dashboard_primary_comparison,
  .st-key-dashboard_dataset_snapshot,
  .st-key-dashboard_contributors,
  .st-key-dashboard_contribution_breakdown,
  .st-key-dashboard_measure_trend,
  .st-key-dashboard_financial_trends,
  .st-key-dashboard_customer_activity,
  .st-key-dashboard_correlation_heatmap,
  .st-key-dashboard_anomaly_screening,
  .st-key-dashboard_descriptive_stats,
  .st-key-dashboard_compare_measures_card,
  .st-key-dashboard_compare_matrix,
  .st-key-dashboard_compare_scatter,
  .st-key-dashboard_compare_spread,
  .st-key-dashboard_compare_trends {
    border-radius: 20px !important;
  }
}
</style>
"""


def render_global_ambience() -> None:
    st.html(
        _GLOBAL_STYLES + _NAVIGATION_GLASS_STYLES + _NAVIGATION_POINTER_SCRIPT,
        unsafe_allow_javascript=True,
    )


def render_dashboard_styles() -> None:
    st.html(_DASHBOARD_STYLES)


def render_page_header(eyebrow: str, title: str, description: str) -> None:
    safe_title = html.escape(title)
    safe_eyebrow = html.escape(eyebrow)
    safe_description = html.escape(description)
    heading_id = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    st.html(
        f"""
        <section class="iq-page-hero" aria-labelledby="iq-heading-{heading_id}">
          <p class="iq-eyebrow">{safe_eyebrow}</p>
          <h1 id="iq-heading-{heading_id}">{safe_title}</h1>
          <p class="iq-description">{safe_description}</p>
        </section>
        """
    )


def render_page_footer() -> None:
    st.html(
        """
        <footer class="iq-page-footer">
          <strong>BUSINESS INTELLIGENCE</strong>
          <span>AI-powered business intelligence · Built around your data</span>
        </footer>
        """
    )
