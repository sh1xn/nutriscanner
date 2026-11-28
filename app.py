import re
import time
import os
import json
import base64
import requests
import cv2
import numpy as np
import pytesseract
from flask import Flask, jsonify, render_template_string, request

app = Flask(__name__)


HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>NutriScan | Live Nutrition Scanner</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght,SOFT@9..144,100..900,0..100&family=Bricolage+Grotesque:opsz,wdth,wght@12..96,75..100,200..800&display=swap" rel="stylesheet">
<style>
/* =====================================================================
   NutriScan — "Sweet Crumb" inspired redesign
   Cobalt blue + white + rust, heavy soft-serif display type, pill buttons,
   tilted ribbon pills, circle "product" cards.
   (Only presentation lives here — all behaviour is in the script below.)
   ===================================================================== */
:root {
    color-scheme: light;
    --blue: #2e4eae;
    --blue-deep: #243f94;
    --blue-ink: #1b2f78;
    --blue-soft: #eaeffc;
    --blue-line: #d3dcf4;
    --muted: #8795b6;
    --ink: #10142b;
    --rust: #a3410f;
    --rust-deep: #86340a;
    --lilac: #dcd9e0;
    --cream: #f6e6d2;
    --display: 'Fraunces', 'Gloock', 'DM Serif Display', Georgia, 'Times New Roman', serif;
    --body: 'Bricolage Grotesque', 'DM Sans', system-ui, -apple-system, 'Segoe UI', sans-serif;
    --emoji: 'Apple Color Emoji', 'Segoe UI Emoji', 'Noto Color Emoji', sans-serif;
}
* { box-sizing: border-box; }
html { scroll-behavior: smooth; background: #fff; }
body {
    margin: 0; min-height: 100vh; overflow-x: hidden;
    font-family: var(--body); font-stretch: 92%; letter-spacing: -.012em; line-height: 1.5;
    color: var(--ink); background: #fff;
    -webkit-font-smoothing: antialiased; text-rendering: optimizeLegibility;
}
::selection { background: var(--blue); color: #fff; }
a { color: inherit; }

/* ---------- loading bar + scan banner ---------- */
#loadingBar { position: fixed; z-index: 2000; inset: 0 0 auto; height: 5px; opacity: 0; pointer-events: none; transition: opacity .22s ease; background: rgba(46, 78, 174, .12); }
#loadingBar.active { opacity: 1; }
#loadingBar .progress { width: 35%; height: 100%; border-radius: 0 8px 8px 0; background: linear-gradient(90deg, var(--blue), #7d97e6, var(--blue)); box-shadow: 0 0 16px rgba(46, 78, 174, .55); animation: loadingSweep 1.15s ease-in-out infinite; }
@keyframes loadingSweep { 0% { transform: translateX(-110%); } 100% { transform: translateX(390%); } }
body.is-loading { cursor: progress; }
body.is-loading button { pointer-events: none; opacity: .7; }
.scan-status {
    display: none; position: sticky; top: 78px; z-index: 100; width: fit-content; max-width: 100%;
    margin: 0 auto 18px; padding: 12px 24px; border-radius: 999px; text-align: center;
    color: #fff; background: var(--blue); font-weight: 600; box-shadow: 0 12px 30px rgba(46, 78, 174, .32);
}
.scan-status.visible { display: block; }

/* ---------- navigation ---------- */
.site-nav {
    position: sticky; top: 0; z-index: 60;
    display: grid; grid-template-columns: 1fr auto 1fr; align-items: center; gap: 20px;
    padding: 15px clamp(18px, 5vw, 76px);
    background: rgba(255, 255, 255, .92); backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
}
.nav-links { display: flex; gap: clamp(18px, 3.4vw, 50px); }
.nav-links.right { justify-content: flex-end; }
.nav-links a { color: var(--muted); text-decoration: none; font-size: 15px; font-weight: 500; transition: color .2s ease; }
.nav-links a:hover { color: var(--blue); }
.nav-logo { display: inline-flex; align-items: center; justify-content: center; gap: 9px; text-decoration: none; color: var(--muted); }
.nav-bowl { font: 22px/1 var(--emoji); }
.nav-logo-text { display: flex; flex-direction: column; text-align: center; font: 500 13px/1.02 var(--display); letter-spacing: .12em; }

/* ---------- hero ---------- */
.hero { position: relative; overflow: hidden; text-align: center; padding-top: clamp(4px, 1.5vw, 18px); }
.hero-title {
    position: relative; margin: 0; white-space: nowrap; text-transform: uppercase;
    font-family: var(--display); font-weight: 900; font-variation-settings: "SOFT" 100, "opsz" 144;
    font-size: clamp(78px, 19vw, 280px); line-height: .8; letter-spacing: -.052em; color: var(--blue);
}
.hero-title span { display: block; }
.hero-title .l1 { transform: translateX(-1.5%); }
.hero-title .l2 { transform: translateX(-19%); }
.hero-title .l3 { transform: translateX(21%); }
.hero-croissant {
    position: absolute; z-index: 2; left: 48%; top: clamp(10px, 5vw, 76px); pointer-events: none;
    font: clamp(130px, 23vw, 330px)/1 var(--emoji); transform: translateX(-50%) rotate(-11deg);
    filter: drop-shadow(0 30px 22px rgba(18, 24, 70, .30));
}
.hero-foot { position: relative; z-index: 3; display: flex; flex-wrap: wrap; align-items: center; justify-content: center; gap: 8px 22px; padding: clamp(22px, 3vw, 40px) 20px clamp(40px, 5vw, 66px); }
.hero-foot p { margin: 0; color: var(--muted); font-size: clamp(15px, 1.5vw, 18px); font-weight: 500; }

/* ---------- pill buttons (reference: blue pill with a white dot) ---------- */
button, .pill {
    display: inline-flex; align-items: center; gap: 10px; margin: 10px 5px 0; padding: 12px 24px 12px 14px;
    border: 0; border-radius: 999px; cursor: pointer; text-decoration: none;
    font: 600 15px/1.1 var(--body); font-stretch: 92%; letter-spacing: -.01em; color: #fff; background: var(--blue);
    box-shadow: 0 10px 22px rgba(46, 78, 174, .22);
    transition: transform .18s ease, background .18s ease, box-shadow .18s ease, filter .18s ease;
}
button::before, .pill::before { content: ""; flex: none; width: 18px; height: 18px; border-radius: 50%; background: #fff; box-shadow: inset 0 0 0 5px rgba(255,255,255,.0), 0 1px 3px rgba(0,0,0,.12); }
button:hover, .pill:hover { transform: translateY(-2px); background: var(--blue-deep); box-shadow: 0 14px 28px rgba(46, 78, 174, .3); }
button:active, .pill:active { transform: translateY(0); }
button.secondary { color: var(--ink); background: var(--lilac); box-shadow: none; }
button.secondary:hover { background: #cfcbd6; box-shadow: 0 8px 18px rgba(16, 20, 43, .10); }
#scanDetectedBtn:not(:disabled) { color: #fff; background: var(--rust); box-shadow: 0 10px 22px rgba(163, 65, 15, .26); }
#scanDetectedBtn:not(:disabled):hover { background: var(--rust-deep); }
button:disabled { opacity: .5; cursor: not-allowed; transform: none; box-shadow: none; }
:focus-visible { outline: 3px solid #7d97e6; outline-offset: 3px; }

/* ---------- story section (reference: cobalt block, tilted serif quote, collage) ---------- */
.about { position: relative; overflow: hidden; background: var(--blue); color: #fff; padding: clamp(64px, 9vw, 120px) clamp(20px, 6vw, 90px) 0; scroll-margin-top: 60px; }
.about-quote {
    margin: 0 auto; max-width: 880px; transform: rotate(-3.2deg);
    font: 600 clamp(30px, 4.7vw, 64px)/.98 var(--display); font-variation-settings: "SOFT" 100, "opsz" 144; letter-spacing: -.055em;
}
.collage { position: relative; max-width: 1040px; height: clamp(430px, 54vw, 640px); margin: clamp(34px, 6vw, 90px) auto 0; }
.collage > * { position: absolute; }
.c-sweets { left: 9%; top: 3%; z-index: 3; display: flex; align-items: center; font: clamp(54px, 8.6vw, 110px)/1 var(--emoji); filter: drop-shadow(0 14px 10px rgba(8, 14, 52, .4)); }
.c-sweets span:nth-child(1) { transform: rotate(-8deg); }
.c-sweets span:nth-child(2) { margin-left: -.18em; transform: translateY(-.22em) rotate(14deg); }
.c-photo {
    left: 25%; top: 7%; z-index: 2; width: 31%; aspect-ratio: 1 / 1.08; border-radius: 26px; overflow: hidden;
    display: grid; place-items: center; font: clamp(80px, 13vw, 170px)/1 var(--emoji);
    background:
        radial-gradient(circle at 22% 28%, rgba(255,255,255,.55) 0 2px, transparent 3px) 0 0 / 38px 38px,
        radial-gradient(circle at 70% 62%, rgba(255,255,255,.4) 0 1.5px, transparent 3px) 0 0 / 52px 52px,
        linear-gradient(145deg, #c88b52, #8a5530 60%, #a56a3b);
    box-shadow: 0 24px 40px rgba(6, 12, 48, .32);
}
.c-photo span { filter: drop-shadow(0 14px 10px rgba(40, 20, 6, .45)); }
.c-cooks {
    left: 8%; bottom: 9%; z-index: 3; width: 17%; aspect-ratio: 1.25; border-radius: 18px; display: grid; place-items: center;
    background: #fbefdc; font: clamp(34px, 5vw, 64px)/1 var(--emoji); box-shadow: 0 14px 28px rgba(6, 12, 48, .28);
}
.c-text { left: 59%; top: 7%; width: 26%; margin: 0; font-size: clamp(13px, 1.35vw, 17px); line-height: 1.32; font-weight: 500; letter-spacing: -.02em; }
.c-cookies { right: 6%; bottom: -9%; z-index: 3; display: flex; flex-direction: column; align-items: center; font: clamp(80px, 13vw, 170px)/.5 var(--emoji); filter: drop-shadow(0 16px 12px rgba(6, 12, 48, .4)); }
.c-cookies span:nth-child(2) { transform: rotate(10deg); margin-left: .12em; }
.c-cookies span:nth-child(3) { transform: rotate(-6deg); }

/* ---------- tilted ribbon pills (reference: "New In") ---------- */
.ribbon { display: flex; flex-wrap: wrap; justify-content: center; padding: clamp(44px, 6vw, 76px) 16px 4px; }
.ribbon-pill {
    display: inline-flex; align-items: center; gap: 9px; margin: 7px -7px; padding: 11px 26px; border-radius: 999px;
    border: 2px solid var(--blue); color: var(--blue); background: #fff;
    font: 600 15px/1 var(--body); font-stretch: 92%; letter-spacing: -.01em; white-space: nowrap;
    transform: rotate(-4deg); transition: transform .22s ease;
}
.ribbon-pill:nth-child(even) { color: #fff; background: var(--blue); transform: rotate(4deg); z-index: 1; }
.ribbon-pill:hover { transform: rotate(0deg) translateY(-3px) scale(1.06); z-index: 2; }
.ribbon-pill span { font: 19px/1 var(--emoji); }

/* ---------- main sections ---------- */
main { max-width: 1260px; margin: 0 auto; padding: clamp(26px, 4vw, 48px) clamp(16px, 3vw, 40px) clamp(50px, 7vw, 90px); }
.layout { display: flex; flex-direction: column; gap: clamp(54px, 7vw, 96px); }
.card { min-width: 0; padding: 0; background: transparent; border: 0; box-shadow: none; }
#scannerSection { text-align: center; scroll-margin-top: 70px; }
#dashboardSection { scroll-margin-top: 70px; }
h2 { margin: 0 0 12px; text-align: center; font: 800 clamp(34px, 4.8vw, 62px)/1 var(--display); font-variation-settings: "SOFT" 100, "opsz" 144; letter-spacing: -.048em; color: var(--blue); }
.status { max-width: 780px; margin: 12px auto; text-align: center; color: var(--muted); font-size: 15px; line-height: 1.6; }
#status { width: fit-content; margin: 16px auto 8px; padding: 10px 22px; border-radius: 999px; color: var(--blue-ink); background: var(--blue-soft); font-weight: 600; }

/* ---------- live camera ---------- */
.video-stage { position: relative; width: 100%; margin: 22px auto 0; overflow: hidden; border: 7px solid var(--blue); border-radius: 36px; background: #0d1741; box-shadow: 0 30px 60px rgba(46, 78, 174, .22); }
#cameraVideo { display: block; width: 100%; height: min(70vh, 760px); min-height: 320px; object-fit: contain; background: #0d1741; }
#detectOverlay { position: absolute; left: 0; top: 0; pointer-events: none; z-index: 2; }
.detect-hud {
    position: absolute; left: 14px; top: 14px; z-index: 3; display: inline-flex; align-items: center; gap: 9px;
    max-width: calc(100% - 28px); padding: 8px 16px; border-radius: 999px; pointer-events: none;
    color: #fff; background: rgba(36, 63, 148, .9); border: 1px solid rgba(255, 255, 255, .25);
    font: 600 13px var(--body); backdrop-filter: blur(6px); -webkit-backdrop-filter: blur(6px);
}
.detect-hud[hidden] { display: none; }
.detect-hud .hud-dot { flex: none; width: 10px; height: 10px; border-radius: 50%; background: #fff; animation: hudPulse 1.3s ease-in-out infinite; }
.detect-hud.mode-found .hud-dot { background: #ffd27a; }
.detect-hud.mode-scan .hud-dot, .detect-hud.mode-done .hud-dot { background: #39e079; }
.detect-hud.mode-off .hud-dot { background: #8e9bc4; animation: none; }
@keyframes hudPulse { 0%, 100% { transform: scale(1); opacity: 1; } 50% { transform: scale(1.5); opacity: .55; } }
.auto-controls { display: flex; flex-wrap: wrap; justify-content: center; gap: 12px 30px; margin: 20px 0 4px; }
.toggle { display: inline-flex; align-items: center; gap: 11px; cursor: pointer; user-select: none; color: var(--blue-ink); font-weight: 600; font-size: 15px; }
.toggle input { position: absolute; opacity: 0; width: 0; height: 0; }
.toggle .track { position: relative; flex: none; width: 48px; height: 28px; border-radius: 999px; background: var(--lilac); transition: background .2s ease; }
.toggle .track::after { content: ''; position: absolute; top: 3px; left: 3px; width: 22px; height: 22px; border-radius: 50%; background: #fff; box-shadow: 0 2px 5px rgba(0, 0, 0, .25); transition: transform .2s ease; }
.toggle input:checked + .track { background: var(--blue); }
.toggle input:checked + .track::after { transform: translateX(20px); }
.toggle input:focus-visible + .track { outline: 3px solid #7d97e6; outline-offset: 2px; }
.toggle input:disabled + .track { opacity: .45; }
.toggle.is-disabled { cursor: not-allowed; opacity: .6; }

/* ---------- dashboard: score panel ---------- */
.score-panel { margin: 28px 0 10px; padding: clamp(22px, 3vw, 38px); text-align: left; color: var(--ink); background: #fff; border: 2px solid var(--blue-line); border-radius: 36px; box-shadow: 0 24px 60px rgba(46, 78, 174, .12); }
.score-panel[hidden] { display: none; }
.score-head { display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between; gap: 6px 16px; margin-bottom: 20px; }
.score-head h3 { margin: 0; font: 800 clamp(24px, 2.8vw, 34px)/1.1 var(--display); font-variation-settings: "SOFT" 100, "opsz" 144; letter-spacing: -.04em; color: var(--blue); }
.score-basis { padding: 6px 14px; border-radius: 999px; color: var(--blue-ink); background: var(--blue-soft); font-size: 13px; font-weight: 600; }
.score-body { display: grid; grid-template-columns: minmax(230px, 300px) minmax(0, 1fr); gap: clamp(22px, 3.4vw, 46px); align-items: center; }
.gauge-wrap { display: flex; flex-direction: column; align-items: center; gap: 12px; }
.gauge-svg { display: block; width: 100%; max-width: 270px; height: auto; }
.gauge-num { font: 900 62px var(--display); fill: var(--blue); letter-spacing: -3px; }
.gauge-sub { font: 600 13px var(--body); fill: var(--muted); letter-spacing: .08em; }
.gauge-grade { font: 800 19px var(--display); letter-spacing: -.02em; }
.grade-strip { display: flex; gap: 6px; width: 100%; max-width: 270px; }
.grade-strip span { flex: 1; padding: 6px 0; border-radius: 999px; text-align: center; color: #fff; font: 800 14px var(--display); opacity: .36; transition: opacity .3s ease, transform .3s ease; }
.grade-strip span.active { opacity: 1; transform: translateY(-3px) scale(1.14); box-shadow: 0 7px 14px rgba(0, 0, 0, .2); }
.breakdown h4 { margin: 0 0 4px; font: 800 20px var(--display); letter-spacing: -.03em; color: var(--blue-ink); }
.breakdown .chart-hint { margin: 0 0 12px; color: var(--muted); font-size: 14px; }
.bar-row { display: grid; grid-template-columns: minmax(105px, 150px) minmax(0, 1fr) 38px; align-items: center; gap: 12px; padding: 7px 0; }
.bar-name { min-width: 0; line-height: 1.25; }
.bar-name strong { display: block; font-size: 15px; color: var(--ink); overflow-wrap: anywhere; }
.bar-name small { display: block; color: var(--muted); font-size: 13px; }
.bar-track { position: relative; height: 18px; border-radius: 999px; overflow: hidden; background: var(--blue-soft);
    background-image: linear-gradient(90deg, transparent calc(25% - 1px), rgba(46,78,174,.16) calc(25% - 1px) 25%, transparent 25% calc(50% - 1px), rgba(46,78,174,.16) calc(50% - 1px) 50%, transparent 50% calc(75% - 1px), rgba(46,78,174,.16) calc(75% - 1px) 75%, transparent 75%); }
.bar-fill { height: 100%; width: 0; border-radius: 999px; transition: width 1s cubic-bezier(.2, .8, .2, 1); }
.bar-val { text-align: right; font: 800 16px var(--display); color: var(--blue-ink); }
.bar-row.is-missing .bar-track { background-image: repeating-linear-gradient(135deg, #eaeffc 0 6px, #dbe3f7 6px 12px); }
.bar-row.is-missing .bar-name strong, .bar-row.is-missing .bar-val { color: #9aa6c4; }
.bar-row.not-counted .bar-fill { opacity: .42; }
.bar-row.not-counted .bar-name small::after { content: ' · not counted'; font-style: italic; }
.bar-axis { display: grid; grid-template-columns: minmax(105px, 150px) minmax(0, 1fr) 38px; gap: 12px; margin-top: 2px; color: #98a4c2; font-size: 11px; font-weight: 600; }
.bar-axis div { display: flex; justify-content: space-between; }
.score-chips { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 16px; }
.score-chip { padding: 7px 14px; border-radius: 999px; font-size: 13px; font-weight: 700; }
.score-chip.good { color: #1f5a2a; background: #e0f1dc; }
.score-chip.watch { color: #7e2f0c; background: #f9e6da; }
.score-notes { margin: 20px 0 0; padding: 16px 0 0 20px; border-top: 2px dashed var(--blue-line); color: var(--muted); font-size: 13.5px; line-height: 1.65; }
.score-notes li { margin: 2px 0; }
.score-unavailable { margin: 0; color: var(--muted); line-height: 1.65; }

/* ---------- dashboard: nutrient cards (reference: circle "product" cards) ---------- */
.metrics { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr)); gap: 18px; margin-top: 26px; }
.metric {
    position: relative; min-width: 0; display: grid; grid-template-columns: 78px minmax(0, 1fr); column-gap: 18px; align-items: center;
    padding: 18px 20px; border-radius: 30px; background: #fff; border: 2px solid var(--blue-line);
    transition: transform .2s ease, border-color .2s ease, box-shadow .2s ease;
}
.metric:hover { transform: translateY(-4px); border-color: var(--blue); box-shadow: 0 18px 36px rgba(46, 78, 174, .16); }
.metric::before { content: "🥐"; grid-row: 1 / 3; display: grid; place-items: center; width: 78px; height: 78px; border-radius: 50%; background: var(--rust); font: 38px/1 var(--emoji); }
.metric:nth-child(4n+2)::before { background: var(--lilac); }
.metric:nth-child(4n+3)::before { background: var(--blue); }
.metric:nth-child(4n+4)::before { background: var(--cream); }
.metric:nth-child(8n+2)::before { content: "🧁"; }
.metric:nth-child(8n+3)::before { content: "🍪"; }
.metric:nth-child(8n+4)::before { content: "🥑"; }
.metric:nth-child(8n+5)::before { content: "🍓"; }
.metric:nth-child(8n+6)::before { content: "🥜"; }
.metric:nth-child(8n+7)::before { content: "🥦"; }
.metric:nth-child(8n+8)::before { content: "🍌"; }
.metric span { display: block; align-self: end; color: var(--ink); font: 700 17px/1.2 var(--body); letter-spacing: -.02em; overflow-wrap: anywhere; }
.metric strong { display: block; align-self: start; margin-top: 4px; color: var(--blue); font: 800 22px/1.2 var(--display); font-variation-settings: "SOFT" 100; letter-spacing: -.03em; overflow-wrap: anywhere; }
.metric.category-card {
    grid-column: 1 / -1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; text-align: center;
    min-height: 300px; padding: clamp(34px, 6vw, 72px) 28px; border: 0; border-radius: 40px; overflow: hidden;
    color: #fff; background: var(--blue);
}
.metric.category-card::before { display: none; }
.metric.category-card span, .metric.category-card strong, .metric.category-card small { align-self: center; }
.metric.category-card:hover { transform: none; box-shadow: 0 26px 50px rgba(46, 78, 174, .3); }
.metric.category-card span { color: #bcd0ff; font: 700 clamp(13px, 1.4vw, 16px)/1.2 var(--body); letter-spacing: .2em; text-transform: uppercase; text-align: center; }
.metric.category-card strong { margin: 0; color: #fff; font: 900 clamp(38px, 6.4vw, 84px)/1 var(--display); font-variation-settings: "SOFT" 100, "opsz" 144; letter-spacing: -.05em; text-align: center; }
.metric.category-card small { max-width: 860px; color: #dbe5ff; font-size: clamp(15px, 1.5vw, 19px); line-height: 1.6; text-align: center; }
.empty-state { grid-column: 1 / -1; padding: 34px; border: 2px dashed #b9c7ee; border-radius: 30px; color: var(--muted); background: var(--blue-soft); line-height: 1.7; text-align: center; }

/* ---------- crop modal ---------- */
.modal { display: none; position: fixed; inset: 0; z-index: 1000; padding: 20px; overflow: auto; background: rgba(13, 23, 65, .7); backdrop-filter: blur(10px); -webkit-backdrop-filter: blur(10px); }
.modal.open { display: flex; align-items: center; justify-content: center; }
.modal-panel { width: min(100%, 1050px); max-height: 94vh; overflow: auto; padding: clamp(18px, 3vw, 32px); color: var(--ink); background: #fff; border: 2px solid var(--blue-line); border-radius: 36px; box-shadow: 0 30px 90px rgba(5, 12, 50, .45); }
.modal-panel h2 { font-size: clamp(28px, 3.4vw, 42px); }
.canvas-wrap { width: 100%; max-height: 65vh; overflow: auto; text-align: center; background: #0d1741; border: 3px solid var(--blue); border-radius: 24px; }
#cropCanvas { display: block; max-width: 100%; height: auto; margin: auto; cursor: crosshair; touch-action: none; }
.modal-actions { display: flex; flex-wrap: wrap; justify-content: center; gap: 4px; margin-top: 8px; }

/* ---------- footer ---------- */
.site-footer { position: relative; overflow: hidden; padding: clamp(46px, 6vw, 76px) 20px clamp(52px, 6vw, 80px); text-align: center; color: #fff; background: var(--blue); scroll-margin-top: 60px; }
.site-footer .made-by { display: block; margin-bottom: 8px; color: #bcd0ff; font: italic 500 17px var(--display); letter-spacing: .02em; }
.site-footer .creator-name { display: inline-block; margin: 6px clamp(10px, 2vw, 22px); font: 800 clamp(22px, 3vw, 36px)/1.15 var(--display); font-variation-settings: "SOFT" 100, "opsz" 144; letter-spacing: -.04em; }

/* ---------- responsive ---------- */
@media (max-width: 900px) {
    .score-body { grid-template-columns: minmax(0, 1fr); }
    .c-text { width: 30%; }
}
@media (max-width: 760px) {
    .site-nav { grid-template-columns: 1fr; gap: 8px; padding: 12px 16px; }
    .nav-logo { order: -1; }
    .nav-links, .nav-links.right { justify-content: center; gap: 22px; }
    .scan-status { top: 96px; }
    .collage { height: auto; display: flex; flex-direction: column; align-items: center; gap: 22px; padding-bottom: 150px; }
    .collage > * { position: relative; inset: auto; }
    .c-photo { width: min(78%, 320px); }
    .c-cooks { width: 120px; }
    .c-text { width: min(100%, 420px); text-align: center; font-size: 16px; }
    .c-cookies { position: absolute; right: 4%; bottom: -8%; }
    .bar-row, .bar-axis { grid-template-columns: minmax(88px, 120px) minmax(0, 1fr) 32px; gap: 9px; }
    #cameraVideo { height: 52vh; min-height: 240px; }
    .video-stage { border-width: 5px; border-radius: 26px; }
}
@media (max-width: 480px) {
    .metric { grid-template-columns: 62px minmax(0, 1fr); column-gap: 14px; padding: 14px 16px; }
    .metric::before { width: 62px; height: 62px; font-size: 30px; }
    button, .pill { padding: 11px 18px 11px 12px; font-size: 14px; }
    .ribbon-pill { padding: 9px 18px; font-size: 14px; }
}
@media (prefers-reduced-motion: reduce) {
    html { scroll-behavior: auto; }
    *, *::before, *::after { transition: none !important; animation: none !important; }
}
/* ---------- Smart Basket entry button (reuses the existing rust accent) ---------- */
.pill.pill-basket { background: var(--rust); box-shadow: 0 10px 22px rgba(163, 65, 15, .26); }
.pill.pill-basket:hover { background: var(--rust-deep); box-shadow: 0 14px 28px rgba(163, 65, 15, .34); }
</style>
</head>
<body id="top">
<div id="loadingBar" aria-hidden="true"><div class="progress"></div></div>

<header class="nutriscan-header">
    <nav class="site-nav" aria-label="Main navigation">
        <div class="nav-links left">
            <a href="#top">Home</a>
            <a href="#about">About</a>
            <a href="#scannerSection">Scan</a>
        </div>
        <a class="nav-logo" href="#top" aria-label="NutriScan home">
            <span class="nav-bowl" aria-hidden="true">🥗</span>
            <span class="nav-logo-text"><span>THE NUTRI</span><span>SCAN</span></span>
        </a>
        <div class="nav-links right">
            <a href="#dashboardSection">Dashboard</a>
            <a href="#dashboardSection">Score</a>
            <a href="/basket">Smart Basket</a>
            <a href="#team">Team</a>
        </div>
    </nav>

    <div class="hero">
        <h1 class="hero-title" aria-label="NutriScan">
            <span class="l1" aria-hidden="true">NutriScan</span>
            <span class="l2" aria-hidden="true">NutriScan</span>
            <span class="l3" aria-hidden="true">NutriScan</span>
        </h1>
        <div class="hero-croissant" aria-hidden="true">🥐</div>
        <div class="hero-foot">
            <p>AI-powered nutrition label recognition with dynamic nutrient cards</p>
            <a class="pill" href="#scannerSection">Start scanning</a>
            <a class="pill pill-basket" href="/basket">Smart Basket – Add Items to Basket</a>
        </div>
    </div>
</header>

<section class="about" id="about">
    <p class="about-quote">Born from a love of honest food, our scanner is a place where technology meets nutrition and curiosity</p>
    <div class="collage" aria-hidden="true">
        <div class="c-sweets"><span>🍪</span><span>🍩</span></div>
        <div class="c-photo"><span>🥗</span></div>
        <div class="c-cooks">👩‍🍳</div>
        <p class="c-text">Hold any nutrition label up to your camera. NutriScan finds the table, reads every row with AI, and scores it out of 100 in just a few seconds. Fresh facts, no fine print.</p>
        <div class="c-cookies"><span>🍪</span><span>🍪</span><span>🍪</span></div>
    </div>
</section>

<div class="ribbon" aria-hidden="true">
    <span class="ribbon-pill"><span>🥑</span>Healthy fats</span>
    <span class="ribbon-pill"><span>🍓</span>Vitamins</span>
    <span class="ribbon-pill"><span>🥜</span>Protein</span>
    <span class="ribbon-pill"><span>🥦</span>Fibre</span>
    <span class="ribbon-pill"><span>🥚</span>Protein</span>
    <span class="ribbon-pill"><span>🍌</span>Energy</span>
    <span class="ribbon-pill"><span>🍫</span>Snacks</span>
    <span class="ribbon-pill"><span>🥣</span>Whole grains</span>
</div>

<main>
<div id="scanProgressStatus" class="scan-status" role="status" aria-live="polite">Connecting to AI and analyzing the nutrition label…</div>
<div class="layout">
<section class="card" id="scannerSection">
    <h2>Live camera scanner</h2>
    <div class="video-stage" id="videoStage">
        <video id="cameraVideo" autoplay playsinline muted aria-label="Live camera feed"></video>
        <canvas id="detectOverlay" aria-hidden="true"></canvas>
        <div class="detect-hud mode-search" id="detectHud" role="status" aria-live="polite" hidden><span class="hud-dot"></span><span id="detectHudText">Looking for a nutrition label…</span></div>
    </div>
    <div class="auto-controls">
        <label class="toggle" id="autoDetectLabel"><input type="checkbox" id="autoDetectToggle" checked><span class="track"></span><span>Auto-detect label</span></label>
        <label class="toggle" id="autoScanLabel"><input type="checkbox" id="autoScanToggle" checked><span class="track"></span><span>Auto-scan when steady</span></label>
    </div>
    <p class="status" id="status">Starting camera...</p>
    <button onclick="openCropTool()">Capture frame &amp; crop label</button>
    <button class="secondary" onclick="scanFullFrame()">Scan full frame</button>
    <button class="secondary" onclick="location.reload()">Restart feed</button>
    <button class="secondary" id="scanDetectedBtn" onclick="scanDetectedNow()" disabled>Scan detected label</button>
    <p class="status">For best results, fill the frame with the nutrition table, keep it flat, and avoid glare. Use “Capture frame &amp; crop label” to select just the table.</p>
</section>
<section class="card" id="dashboardSection">
    <h2>Nutrition dashboard</h2>
    <p class="status">Values are extracted from the visible label. Always verify them against the original packaging.</p>
    <div class="score-panel" id="scorePanel" hidden></div>
    <div class="metrics" id="dynamicMetrics">
        <div class="empty-state">Scan a nutrition label to display the readings found on that package. Each scan replaces these cards with the new label's contents.</div>
    </div>
</section>
</div>
</main>
<footer class="site-footer" id="team">
    <span class="made-by">made by</span>
    <span class="creator-name">Anahita Singh</span>
    <span class="creator-name">Aryan Dutta purkayastha</span>
    <span class="creator-name">Yuvakshi Jyala</span>
</footer>

<div class="modal" id="cropModal" role="dialog" aria-modal="true" aria-labelledby="cropTitle">
  <div class="modal-panel">
    <h2 id="cropTitle">Crop the nutrition table</h2>
    <p class="status">Drag across the image to draw a rectangle around the nutrition facts table. Include the text and numbers, but exclude surrounding packaging where possible.</p>
    <div class="canvas-wrap"><canvas id="cropCanvas"></canvas></div>
    <p class="status" id="cropStatus">Take a snapshot, then drag to select the label.</p>
    <div class="modal-actions">
      <button onclick="scanCrop()">Scan selected area</button>
      <button class="secondary" onclick="clearSelection()">Clear selection</button>
      <button class="secondary" onclick="closeCropTool()">Cancel</button>
    </div>
  </div>
</div>

<script>
const cameraVideo = document.getElementById("cameraVideo");
const cropCanvas = document.getElementById("cropCanvas");
const cropCtx = cropCanvas.getContext("2d");
const cropStatus = document.getElementById("cropStatus");
const cropModal = document.getElementById("cropModal");
let snapshotCanvas = document.createElement("canvas");
let selection = null;
let dragStart = null;
let isDragging = false;

function setStatus(message) {
    document.getElementById("status").textContent = message;
}


async function startCamera() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        setStatus("Camera access is not supported here. Open NutriScan over HTTPS in a modern browser.");
        return;
    }
    try {
        setStatus("Requesting camera permission…");
        const stream = await navigator.mediaDevices.getUserMedia({
            audio: false,
            video: {
                facingMode: { ideal: "environment" },
                width: { ideal: 1920 },
                height: { ideal: 1080 }
            }
        });
        cameraVideo.srcObject = stream;
        await cameraVideo.play();
        setStatus("Camera ready. Position the nutrition label inside the frame.");
    } catch (error) {
        console.error("Camera start failed:", error);
        setStatus("Could not start the camera. Allow camera permission in your browser and make sure the site uses HTTPS.");
    }
}
window.addEventListener("beforeunload", () => {
    if (cameraVideo.srcObject) {
        cameraVideo.srcObject.getTracks().forEach(track => track.stop());
    }
});

function openCropTool() {
    if (!cameraVideo.videoWidth || !cameraVideo.videoHeight) {
        setStatus("Camera frame is not ready yet. Wait a moment and try again.");
        return;
    }

    // Freeze the currently displayed camera frame into a snapshot.
    snapshotCanvas.width = cameraVideo.videoWidth;
    snapshotCanvas.height = cameraVideo.videoHeight;
    snapshotCanvas.getContext("2d").drawImage(
        cameraVideo, 0, 0, snapshotCanvas.width, snapshotCanvas.height
    );

    cropCanvas.width = snapshotCanvas.width;
    cropCanvas.height = snapshotCanvas.height;
    cropCtx.drawImage(snapshotCanvas, 0, 0);
    selection = null;
    dragStart = null;
    isDragging = false;
    cropStatus.textContent = "Drag a rectangle around only the nutrition facts table.";
    cropModal.classList.add("open");
}

function closeCropTool() {
    cropModal.classList.remove("open");
}

function canvasPoint(event) {
    const rect = cropCanvas.getBoundingClientRect();
    return {
        x: Math.max(0, Math.min(cropCanvas.width,
            (event.clientX - rect.left) * cropCanvas.width / rect.width)),
        y: Math.max(0, Math.min(cropCanvas.height,
            (event.clientY - rect.top) * cropCanvas.height / rect.height))
    };
}

function redrawSelection(currentPoint = null) {
    cropCtx.clearRect(0, 0, cropCanvas.width, cropCanvas.height);
    cropCtx.drawImage(snapshotCanvas, 0, 0);

    const box = selection || (dragStart && currentPoint ? {
        x: Math.min(dragStart.x, currentPoint.x),
        y: Math.min(dragStart.y, currentPoint.y),
        w: Math.abs(currentPoint.x - dragStart.x),
        h: Math.abs(currentPoint.y - dragStart.y)
    } : null);

    if (box && box.w > 0 && box.h > 0) {
        cropCtx.fillStyle = "rgba(0, 0, 0, 0.35)";
        cropCtx.fillRect(0, 0, cropCanvas.width, cropCanvas.height);
        cropCtx.clearRect(box.x, box.y, box.w, box.h);
        cropCtx.drawImage(
            snapshotCanvas, box.x, box.y, box.w, box.h,
            box.x, box.y, box.w, box.h
        );
        cropCtx.strokeStyle = "#39e079";
        cropCtx.lineWidth = Math.max(3, cropCanvas.width / 500);
        cropCtx.strokeRect(box.x, box.y, box.w, box.h);
    }
}

cropCanvas.addEventListener("pointerdown", event => {
    event.preventDefault();
    cropCanvas.setPointerCapture(event.pointerId);
    dragStart = canvasPoint(event);
    selection = null;
    isDragging = true;
});

cropCanvas.addEventListener("pointermove", event => {
    if (!isDragging) return;
    redrawSelection(canvasPoint(event));
});

cropCanvas.addEventListener("pointerup", event => {
    if (!isDragging) return;
    const end = canvasPoint(event);
    selection = {
        x: Math.round(Math.min(dragStart.x, end.x)),
        y: Math.round(Math.min(dragStart.y, end.y)),
        w: Math.round(Math.abs(end.x - dragStart.x)),
        h: Math.round(Math.abs(end.y - dragStart.y))
    };
    isDragging = false;
    dragStart = null;
    redrawSelection();
    cropStatus.textContent = selection.w > 30 && selection.h > 30
        ? "Crop selected. Click “Scan selected area”."
        : "Selection is too small. Drag a larger rectangle around the table.";
});

function clearSelection() {
    selection = null;
    dragStart = null;
    isDragging = false;
    cropCtx.clearRect(0, 0, cropCanvas.width, cropCanvas.height);
    cropCtx.drawImage(snapshotCanvas, 0, 0);
    cropStatus.textContent = "Selection cleared. Drag around the nutrition table.";
}

async function scanCrop() {
    if (!selection || selection.w < 30 || selection.h < 30) {
        cropStatus.textContent = "First drag a rectangle around the nutrition table.";
        return;
    }

    const crop = document.createElement("canvas");
    crop.width = selection.w;
    crop.height = selection.h;
    crop.getContext("2d").drawImage(
        snapshotCanvas,
        selection.x, selection.y, selection.w, selection.h,
        0, 0, selection.w, selection.h
    );

    cropStatus.textContent = "Scanning cropped label...";
    const blob = await new Promise(resolve => crop.toBlob(resolve, "image/png"));
    if (!blob) {
        cropStatus.textContent = "Could not create the crop. Please try again.";
        return;
    }

    const formData = new FormData();
    formData.append("image", blob, "nutrition-crop.png");
    await sendScanRequest(formData);
    closeCropTool();
}

async function scanFullFrame() {
    if (!cameraVideo.videoWidth || !cameraVideo.videoHeight) {
        setStatus("Camera frame is not ready yet. Wait a moment and try again.");
        return;
    }
    const canvas = document.createElement("canvas");
    canvas.width = cameraVideo.videoWidth;
    canvas.height = cameraVideo.videoHeight;
    canvas.getContext("2d").drawImage(cameraVideo, 0, 0);
    const blob = await new Promise(resolve => canvas.toBlob(resolve, "image/png"));
    const formData = new FormData();
    formData.append("image", blob, "full-frame.png");
    await sendScanRequest(formData);
}

function renderDynamicDashboard(rows, category = null) {
    const container = document.getElementById("dynamicMetrics");
    container.replaceChildren();
    if (!rows.length) {
        const empty = document.createElement("div");
        empty.className = "empty-state";
        empty.textContent = "No clear label/value rows were detected. Try a tighter crop, better lighting, or a straighter angle. Try a tighter crop, better lighting, or a straighter angle.";
        container.appendChild(empty);
    }
    rows.forEach((row, index) => {
        const card = document.createElement("div");
        card.className = "metric";
        const label = document.createElement("span");
        label.textContent = row.label || `Recognized line ${index + 1}`;
        const value = document.createElement("strong");
        value.textContent = row.value || row.text;
        card.append(label, value);
        container.appendChild(card);
    });
    // Show the AI food classification after the extracted nutrient readings.
    if (category && category.label) {
        const categoryCard = document.createElement("div");
        categoryCard.className = "metric category-card";
        const categoryLabel = document.createElement("span");
        categoryLabel.textContent = "AI food classification";
        const categoryValue = document.createElement("strong");
        categoryValue.textContent = category.label;
        categoryCard.append(categoryLabel, categoryValue);
        if (category.reason) {
            const reason = document.createElement("small");
            reason.textContent = category.reason;
            categoryCard.appendChild(reason);
        }
        container.appendChild(categoryCard);
    }
}

function setScanLoading(isLoading) {
    const bar = document.getElementById("loadingBar");
    const status = document.getElementById("scanProgressStatus");
    bar.classList.toggle("active", isLoading);
    document.body.classList.toggle("is-loading", isLoading);
    status.classList.toggle("visible", isLoading);
    if (isLoading) {
        status.textContent = "Analyzing label with AI… This can take a few seconds.";
        setStatus("Sending the selected label to the AI service…");
    }
}

async function sendScanRequest(formData) {
    setScanLoading(true);
    try {
        const response = await fetch("/scan", {method: "POST", body: formData});
        let data;
        try {
            data = await response.json();
        } catch (_) {
            throw new Error("The server returned an invalid response.");
        }
        if (!response.ok) {
            throw new Error(data.error || `Scan request failed (${response.status}).`);
        }
        renderDynamicDashboard(data.rows || [], data.category || null);
        renderScorePanel(data.score || null);
        setStatus(data.error || "Scan complete. Please verify the extracted text against the package.");
        document.getElementById("dashboardSection").scrollIntoView({behavior: "smooth", block: "start"});
    } catch (error) {
        setStatus(error.message || "Could not scan. Check that the Flask server is running.");
    } finally {
        setScanLoading(false);
    }
}

/* =====================================================================
   NEW: live label auto-detection, auto-scan and nutrition score graph
   (everything above this block is the original scanner, unchanged)
   ===================================================================== */
const detectOverlay = document.getElementById("detectOverlay");
const overlayCtx = detectOverlay.getContext("2d");
const detectHud = document.getElementById("detectHud");
const detectHudText = document.getElementById("detectHudText");
const autoDetectToggle = document.getElementById("autoDetectToggle");
const autoScanToggle = document.getElementById("autoScanToggle");
const autoScanLabel = document.getElementById("autoScanLabel");
const scanDetectedBtn = document.getElementById("scanDetectedBtn");
const detectFrame = document.createElement("canvas");

const DETECT_INTERVAL_MS = 280;      // how often a camera frame is checked
const STABLE_FRAMES_NEEDED = 3;      // consecutive verified detections (~2-3 s) before auto-scan
const MIN_CROP_PIXELS = 40;
let detectBox = null;                // latest detection, normalised 0..1
let drawnBox = null;                 // smoothed box that is actually drawn
let stableFrames = 0;
let stableAnchor = null;
let missedFrames = 0;
let scannedBox = null;               // label already scanned (prevents re-scan loops)
let autoScanPending = false;
let detectFailures = 0;
let detectLoopStarted = false;
let overlayAlpha = 0;
let hudMode = "";

function isScanBusy() {
    return document.body.classList.contains("is-loading");
}

function boxIou(a, b) {
    if (!a || !b) return 0;
    const ix = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
    const iy = Math.max(0, Math.min(a.y + a.h, b.y + b.h) - Math.max(a.y, b.y));
    const inter = ix * iy;
    const union = a.w * a.h + b.w * b.h - inter;
    return union > 0 ? inter / union : 0;
}

function setHud(mode, text) {
    if (hudMode === mode && detectHudText.textContent === text) return;
    hudMode = mode;
    detectHud.className = "detect-hud mode-" + mode;
    detectHudText.textContent = text;
    detectHud.hidden = false;
}

function refreshDetectControls() {
    const on = autoDetectToggle.checked;
    autoScanToggle.disabled = !on;
    autoScanLabel.classList.toggle("is-disabled", !on);
    scanDetectedBtn.disabled = !(on && detectBox);
}

autoDetectToggle.addEventListener("change", () => {
    detectBox = null;
    stableFrames = 0;
    stableAnchor = null;
    missedFrames = 0;
    scannedBox = null;
    refreshDetectControls();
    if (autoDetectToggle.checked) {
        setHud("search", "Looking for a nutrition label…");
    } else {
        setHud("off", "Auto-detect is off");
    }
});

async function grabDetectFrame() {
    const vw = cameraVideo.videoWidth, vh = cameraVideo.videoHeight;
    const scale = Math.min(1, 1280 / Math.max(vw, vh));   // enough pixels for the server to read small print
    detectFrame.width = Math.max(1, Math.round(vw * scale));
    detectFrame.height = Math.max(1, Math.round(vh * scale));
    detectFrame.getContext("2d").drawImage(cameraVideo, 0, 0, detectFrame.width, detectFrame.height);
    return new Promise(resolve => detectFrame.toBlob(resolve, "image/jpeg", 0.85));
}

async function captureDetectedLabel(box) {
    const vw = cameraVideo.videoWidth, vh = cameraVideo.videoHeight;
    const sx = Math.max(0, Math.round(box.x * vw));
    const sy = Math.max(0, Math.round(box.y * vh));
    const sw = Math.min(vw - sx, Math.round(box.w * vw));
    const sh = Math.min(vh - sy, Math.round(box.h * vh));
    if (sw < MIN_CROP_PIXELS || sh < MIN_CROP_PIXELS) return null;
    // Crop from the live video at full camera resolution (not the small detection frame).
    const crop = document.createElement("canvas");
    crop.width = sw;
    crop.height = sh;
    crop.getContext("2d").drawImage(cameraVideo, sx, sy, sw, sh, 0, 0, sw, sh);
    return new Promise(resolve => crop.toBlob(resolve, "image/png"));
}

async function scanDetectedBox(box, source) {
    if (autoScanPending || isScanBusy()) return;
    autoScanPending = true;
    try {
        const blob = await captureDetectedLabel(box);
        if (!blob) {
            setStatus("The detected label is too small in the frame. Move closer and try again.");
            return;
        }
        scannedBox = { x: box.x, y: box.y, w: box.w, h: box.h };
        const formData = new FormData();
        formData.append("image", blob, "auto-detected-label.png");
        setHud("scan", source === "auto" ? "Label locked — scanning…" : "Scanning detected label…");
        await sendScanRequest(formData);
        if (autoDetectToggle.checked) setHud("done", "Scanned ✓ — show another label to scan again");
    } finally {
        autoScanPending = false;
    }
}

async function scanDetectedNow() {
    if (!detectBox) {
        setStatus("No label is detected right now. Bring the nutrition table into view first.");
        return;
    }
    await scanDetectedBox(detectBox, "manual");
}

function handleDetection(data) {
    if (data && data.found && data.box) {
        missedFrames = 0;
        detectBox = data.box;
        if (stableAnchor && boxIou(stableAnchor, data.box) >= 0.6) {
            stableFrames += 1;
        } else {
            stableAnchor = data.box;
            stableFrames = 1;
        }
        const alreadyScanned = scannedBox && boxIou(scannedBox, data.box) >= 0.45;
        if (!alreadyScanned && scannedBox) scannedBox = null;   // a different label appeared
        if (alreadyScanned) {
            setHud("done", "Scanned ✓ — show another label to scan again");
        } else if (isScanBusy()) {
            setHud("scan", "Scanning…");
        } else if (autoScanToggle.checked) {
            setHud("found", stableFrames >= STABLE_FRAMES_NEEDED ? "Label locked" : "Label detected — hold steady");
            if (stableFrames >= STABLE_FRAMES_NEEDED && !autoScanPending) {
                scanDetectedBox(data.box, "auto");
            }
        } else {
            setHud("found", "Label detected — tap “Scan detected label”");
        }
    } else {
        missedFrames += 1;
        stableFrames = 0;
        stableAnchor = null;
        if (missedFrames >= 2) detectBox = null;
        if (missedFrames >= 6) scannedBox = null;       // label left the view: ready for the next one
        if (!isScanBusy() && !autoScanPending) setHud("search", "Looking for a nutrition label…");
    }
    refreshDetectControls();
}

async function detectTick() {
    let delay = DETECT_INTERVAL_MS;
    try {
        const ready = autoDetectToggle.checked && cameraVideo.videoWidth && !document.hidden
            && !cropModal.classList.contains("open") && !isScanBusy();
        if (ready) {
            const blob = await grabDetectFrame();
            if (blob) {
                const formData = new FormData();
                formData.append("image", blob, "frame.jpg");
                const response = await fetch("/detect", { method: "POST", body: formData });
                if (!response.ok) throw new Error("detect failed " + response.status);
                handleDetection(await response.json());
                detectFailures = 0;
            }
        }
    } catch (error) {
        detectFailures += 1;
        if (detectFailures >= 4) {
            delay = 3000;
            detectBox = null;
            setHud("off", "Auto-detect unavailable — use the buttons below");
        }
    }
    setTimeout(detectTick, delay);
}

function startDetection() {
    if (detectLoopStarted) return;
    detectLoopStarted = true;
    setHud("search", "Looking for a nutrition label…");
    refreshDetectControls();
    detectTick();
}
cameraVideo.addEventListener("playing", startDetection);

function roundedRectPath(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
}

function drawOverlay(time) {
    requestAnimationFrame(drawOverlay);
    const cssW = cameraVideo.clientWidth, cssH = cameraVideo.clientHeight;
    if (!cssW || !cssH) return;
    // Keep the canvas exactly on top of the video's content area (inside its border).
    const left = cameraVideo.offsetLeft + cameraVideo.clientLeft;
    const top = cameraVideo.offsetTop + cameraVideo.clientTop;
    const dpr = window.devicePixelRatio || 1;
    const pw = Math.round(cssW * dpr), ph = Math.round(cssH * dpr);
    if (detectOverlay.width !== pw || detectOverlay.height !== ph) {
        detectOverlay.width = pw;
        detectOverlay.height = ph;
    }
    detectOverlay.style.left = left + "px";
    detectOverlay.style.top = top + "px";
    detectOverlay.style.width = cssW + "px";
    detectOverlay.style.height = cssH + "px";
    const ctx = overlayCtx;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, cssW, cssH);

    const vw = cameraVideo.videoWidth, vh = cameraVideo.videoHeight;
    if (!vw || !vh) return;
    const wanted = detectBox && autoDetectToggle.checked ? 1 : 0;
    overlayAlpha += (wanted - overlayAlpha) * 0.25;
    if (detectBox) {
        drawnBox = drawnBox
            ? {
                x: drawnBox.x + (detectBox.x - drawnBox.x) * 0.35,
                y: drawnBox.y + (detectBox.y - drawnBox.y) * 0.35,
                w: drawnBox.w + (detectBox.w - drawnBox.w) * 0.35,
                h: drawnBox.h + (detectBox.h - drawnBox.h) * 0.35
            }
            : { x: detectBox.x, y: detectBox.y, w: detectBox.w, h: detectBox.h };
    }
    if (overlayAlpha < 0.02 || !drawnBox) {
        if (!wanted) drawnBox = null;
        return;
    }

    // Map normalised video coordinates to the letter-boxed (object-fit: contain) display.
    const fit = Math.min(cssW / vw, cssH / vh);
    const dispW = vw * fit, dispH = vh * fit;
    const offX = (cssW - dispW) / 2, offY = (cssH - dispH) / 2;
    const bx = offX + drawnBox.x * dispW, by = offY + drawnBox.y * dispH;
    const bw = drawnBox.w * dispW, bh = drawnBox.h * dispH;

    const busy = isScanBusy();
    const done = !busy && scannedBox && boxIou(scannedBox, detectBox || drawnBox) >= 0.45;
    const color = busy || done ? "#39e079" : "#ffffff";

    ctx.save();
    ctx.globalAlpha = overlayAlpha;

    // Soft dimming outside the label so it stands out.
    ctx.fillStyle = "rgba(12, 22, 66, 0.34)";
    ctx.beginPath();
    ctx.rect(0, 0, cssW, cssH);
    ctx.rect(bx, by, bw, bh);
    ctx.fill("evenodd");

    // Outline + corner brackets.
    ctx.strokeStyle = color;
    ctx.lineWidth = 2;
    ctx.strokeRect(bx, by, bw, bh);
    const arm = Math.max(12, Math.min(30, bw * 0.2, bh * 0.2));
    ctx.lineWidth = 5;
    ctx.lineCap = "round";
    ctx.lineJoin = "round";
    ctx.beginPath();
    ctx.moveTo(bx, by + arm); ctx.lineTo(bx, by); ctx.lineTo(bx + arm, by);
    ctx.moveTo(bx + bw - arm, by); ctx.lineTo(bx + bw, by); ctx.lineTo(bx + bw, by + arm);
    ctx.moveTo(bx + bw, by + bh - arm); ctx.lineTo(bx + bw, by + bh); ctx.lineTo(bx + bw - arm, by + bh);
    ctx.moveTo(bx + arm, by + bh); ctx.lineTo(bx, by + bh); ctx.lineTo(bx, by + bh - arm);
    ctx.stroke();

    // Sweeping scan line while the label is being analysed.
    if (busy) {
        const sweep = by + ((time / 1100) % 1) * bh;
        const grad = ctx.createLinearGradient(0, sweep - 14, 0, sweep + 14);
        grad.addColorStop(0, "rgba(57, 224, 121, 0)");
        grad.addColorStop(0.5, "rgba(57, 224, 121, 0.55)");
        grad.addColorStop(1, "rgba(57, 224, 121, 0)");
        ctx.fillStyle = grad;
        ctx.fillRect(bx, sweep - 14, bw, 28);
    }

    // Hold-steady progress bar along the bottom edge.
    if (!busy && !done && autoScanToggle.checked) {
        const progress = Math.min(1, stableFrames / STABLE_FRAMES_NEEDED);
        ctx.fillStyle = "rgba(255, 255, 255, 0.4)";
        roundedRectPath(ctx, bx + 8, by + bh - 14, Math.max(0, bw - 16), 6, 3);
        ctx.fill();
        if (progress > 0) {
            ctx.fillStyle = progress >= 1 ? "#39e079" : "#ffffff";
            roundedRectPath(ctx, bx + 8, by + bh - 14, Math.max(6, (bw - 16) * progress), 6, 3);
            ctx.fill();
        }
    }

    // Caption chip.
    const caption = busy ? "Scanning label…" : done ? "Label scanned ✓" : "Nutrition label";
    ctx.font = "700 12px 'DM Sans', sans-serif";
    const chipW = ctx.measureText(caption).width + 20, chipH = 24;
    const chipX = Math.min(Math.max(bx, 4), Math.max(4, cssW - chipW - 4));
    const chipY = by - chipH - 6 >= 2 ? by - chipH - 6 : by + 6;
    ctx.fillStyle = color;
    roundedRectPath(ctx, chipX, chipY, chipW, chipH, 12);
    ctx.fill();
    ctx.fillStyle = "#1b2f78";
    ctx.textBaseline = "middle";
    ctx.fillText(caption, chipX + 10, chipY + chipH / 2 + 1);
    ctx.restore();
}
requestAnimationFrame(drawOverlay);

/* ---------- Nutrition score panel (gauge + breakdown chart) ---------- */
const GRADE_COLORS = [["A", "#2e8b3d"], ["B", "#7fae2f"], ["C", "#e0a820"], ["D", "#e9822b"], ["E", "#d4433a"]];

function mk(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function svgEl(tag, attrs) {
    const node = document.createElementNS("http://www.w3.org/2000/svg", tag);
    Object.keys(attrs || {}).forEach(key => node.setAttribute(key, attrs[key]));
    return node;
}

function barColor(value) {
    if (value >= 80) return "#2e8b3d";
    if (value >= 60) return "#7fae2f";
    if (value >= 40) return "#e0a820";
    if (value >= 20) return "#e9822b";
    return "#d4433a";
}

function afterPaint(fn) {
    requestAnimationFrame(() => requestAnimationFrame(fn));
}

function buildGauge(score) {
    const radius = 88, circumference = 2 * Math.PI * radius;
    const svg = svgEl("svg", {
        viewBox: "0 0 220 220", class: "gauge-svg", role: "img",
        "aria-label": "Nutrition score " + score.score + " out of 100, grade " + score.grade
    });
    svg.appendChild(svgEl("circle", { cx: 110, cy: 110, r: radius, fill: "none", stroke: "#dfe6f7", "stroke-width": 18 }));
    const arc = svgEl("circle", {
        cx: 110, cy: 110, r: radius, fill: "none", stroke: score.color, "stroke-width": 18,
        "stroke-linecap": "round", transform: "rotate(-90 110 110)"
    });
    arc.style.strokeDasharray = "0 " + circumference;
    arc.style.transition = "stroke-dasharray 1.3s cubic-bezier(.2,.8,.2,1)";
    svg.appendChild(arc);
    const number = svgEl("text", { x: 110, y: 120, "text-anchor": "middle", class: "gauge-num" });
    number.textContent = "0";
    const caption = svgEl("text", { x: 110, y: 146, "text-anchor": "middle", class: "gauge-sub" });
    caption.textContent = "OUT OF 100";
    svg.append(number, caption);

    afterPaint(() => { arc.style.strokeDasharray = (circumference * score.score / 100) + " " + circumference; });
    const started = performance.now(), duration = 1300;
    function tick(now) {
        const t = Math.min(1, (now - started) / duration);
        number.textContent = String(Math.round(score.score * (1 - Math.pow(1 - t, 3))));
        if (t < 1) requestAnimationFrame(tick);
    }
    requestAnimationFrame(tick);
    return svg;
}

function buildBreakdown(components) {
    const box = mk("div", "breakdown");
    box.appendChild(mk("h4", null, "Nutrient breakdown"));
    box.appendChild(mk("p", "chart-hint", "Each bar shows how favourable that nutrient is (0–100). Longer is better."));
    components.forEach(item => {
        const row = mk("div", "bar-row" + (item.found ? "" : " is-missing") + (item.counted ? "" : " not-counted"));
        const name = mk("div", "bar-name");
        name.append(mk("strong", null, item.label), mk("small", null, item.value));
        const track = mk("div", "bar-track");
        const fill = mk("div", "bar-fill");
        fill.style.background = barColor(item.sub_score);
        track.appendChild(fill);
        row.append(name, track, mk("div", "bar-val", item.found ? String(item.sub_score) : "–"));
        box.appendChild(row);
        if (item.found) afterPaint(() => { fill.style.width = item.sub_score + "%"; });
    });
    const axis = mk("div", "bar-axis");
    const ticks = mk("div");
    ["0", "25", "50", "75", "100"].forEach(t => ticks.appendChild(mk("span", null, t)));
    axis.append(mk("div"), ticks, mk("div"));
    box.appendChild(axis);

    const good = components.filter(c => c.found && c.counted && c.sub_score >= 80).map(c => c.label);
    const watch = components.filter(c => c.found && c.kind === "limit" && c.sub_score <= 40).map(c => c.label);
    if (good.length || watch.length) {
        const chips = mk("div", "score-chips");
        if (good.length) chips.appendChild(mk("span", "score-chip good", "Works in its favour: " + good.join(", ")));
        if (watch.length) chips.appendChild(mk("span", "score-chip watch", "Watch out for: " + watch.join(", ")));
        box.appendChild(chips);
    }
    return box;
}

function renderScorePanel(score) {
    const panel = document.getElementById("scorePanel");
    try {
        panel.replaceChildren();
        if (!score) {
            panel.hidden = true;
            return;
        }
        panel.hidden = false;
        const head = mk("div", "score-head");
        head.appendChild(mk("h3", null, "Nutrition score"));
        if (score.available && score.basis) head.appendChild(mk("span", "score-basis", "Scored on: " + score.basis));
        panel.appendChild(head);

        if (!score.available) {
            panel.appendChild(mk("p", "score-unavailable", score.reason || "A score could not be calculated for this scan."));
            return;
        }

        const body = mk("div", "score-body");
        const gaugeWrap = mk("div", "gauge-wrap");
        gaugeWrap.appendChild(buildGauge(score));
        const verdict = mk("div", "gauge-grade", "Grade " + score.grade + " · " + score.verdict);
        verdict.style.color = score.color;
        gaugeWrap.appendChild(verdict);
        const strip = mk("div", "grade-strip");
        GRADE_COLORS.forEach(pair => {
            const cell = mk("span", pair[0] === score.grade ? "active" : "", pair[0]);
            cell.style.background = pair[1];
            strip.appendChild(cell);
        });
        gaugeWrap.appendChild(strip);
        body.append(gaugeWrap, buildBreakdown(score.components || []));
        panel.appendChild(body);

        if (score.notes && score.notes.length) {
            const list = mk("ul", "score-notes");
            score.notes.forEach(note => list.appendChild(mk("li", null, note)));
            panel.appendChild(list);
        }
    } catch (error) {
        console.error("Could not draw the score panel:", error);
        panel.hidden = true;
    }
}

startCamera();
</script>
</body>
</html>
"""

def parse_nutrition(text):
    result = {
        "calories": "",
        "protein": "",
        "carbs": "",
        "fat": "",
        "sugar": "",
        "sodium": "",
    }

    normalized = text.lower().replace(",", ".")
    normalized = normalized.replace("—", "-").replace("–", "-")

    patterns = {
        "calories": (
            r"(?:energy|calories|kcal)\s*[:\-]?\s*"
            r"(\d+(?:\.\d+)?)\s*(?:kcal|cal)?"
        ),
        "protein": (
            r"protein(?:s)?\s*[:\-]?\s*"
            r"(\d+(?:\.\d+)?)\s*(?:g|gm|grams?)?\b"
        ),
        "carbs": (
            r"(?:total\s+)?carbohydrates?"
            r"\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:g|gm)?\b"
        ),
        "fat": (
            r"(?:total\s+)?fat\s*[:\-]?\s*"
            r"(\d+(?:\.\d+)?)\s*(?:g|gm)?\b"
        ),
        "sugar": (
            r"(?:total\s+)?sugars?"
            r"\s*[:\-]?\s*(\d+(?:\.\d+)?)\s*(?:g|gm)?\b"
        ),
        "sodium": (
            r"sodium\s*[:\-]?\s*"
            r"(\d+(?:\.\d+)?)\s*(?:mg|g)?\b"
        ),
    }

    for key, pattern in patterns.items():
        match = re.search(pattern, normalized, re.IGNORECASE)
        if match:
            result[key] = match.group(1)

    return result



def extract_dynamic_rows(text):
    """Turn OCR lines into flexible label/value cards without fixed nutrient categories."""
    rows = []
    seen = set()
    for raw_line in text.splitlines():
        line = re.sub(r"\s+", " ", raw_line).strip(" |\t:;-")
        if len(line) < 2:
            continue
        # Keep only meaningful rows; nutrition labels often put several values on a line.
        numbers = list(re.finditer(r"(?<![A-Za-z])\d+(?:[.,]\d+)?%?", line))
        if numbers:
            first_number = numbers[0]
            label = line[:first_number.start()].strip(" :|-=\t")
            value = line[first_number.start():].strip(" :|-=\t")
            # If OCR starts a row with a number, keep the complete row instead of guessing a label.
            if not label or not re.search(r"[A-Za-z]{2}", label):
                label = "Nutrition reading"
                value = line
        else:
            # Include headings (e.g. Vitamins, Minerals, Per serving) as readable text cards too.
            label = line[:70]
            value = line
        key = (label.lower(), value.lower())
        if key in seen:
            continue
        seen.add(key)
        rows.append({"label": label[:100], "value": value[:220], "text": line[:220]})
    return rows[:80]


def run_ocr(image):
    """Run several OCR passes and choose the result most likely to contain label text."""
    if image is None or image.size == 0:
        return ""

    # Upscale the selected crop; a tight crop gives OCR less irrelevant detail.
    height, width = image.shape[:2]
    scale = max(2, min(4, 1800 // max(width, height, 1)))
    enlarged = cv2.resize(
        image, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
    )

    gray = cv2.cvtColor(enlarged, cv2.COLOR_BGR2GRAY) if len(enlarged.shape) == 3 else enlarged
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)
    sharpened = cv2.addWeighted(
        enhanced, 1.6, cv2.GaussianBlur(enhanced, (0, 0), 2), -0.6, 0
    )
    _, otsu = cv2.threshold(
        sharpened, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    adaptive = cv2.adaptiveThreshold(
        sharpened, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY, 31, 11
    )

    candidates = []
    # Nutrition labels are usually table-like; psm 6, 11 and  a single text line mode
    # can produce different useful results.
    for processed in (gray, enhanced, sharpened, otsu, adaptive):
        for psm in (6, 11, 12):
            try:
                result = pytesseract.image_to_string(
                    processed, config=f"--oem 3 --psm {psm}"
                ).strip()
                if result:
                    candidates.append(result)
            except Exception as exc:
                print("Optional Tesseract OCR unavailable:", exc)
                break

    keywords = (
        "energy", "calories", "protein", "carbohydrate", "carbohydrates",
        "fat", "sugar", "sodium", "nutrition", "serving", "kcal",
        "nutritional", "saturated", "cholesterol"
    )

    def score(text):
        lower = text.lower()
        words = re.findall(r"[a-zA-Z]{2,}", lower)
        digits = re.findall(r"\d+(?:\.\d+)?", lower)
        keyword_hits = sum(lower.count(word) for word in keywords)
        # Reward nutrition terms and numeric values, not just lots of random letters.
        return keyword_hits * 30 + len(digits) * 8 + len(words) * 1.2

    return max(candidates, key=score) if candidates else ""




def analyze_with_groq(image):
    """Read a nutrition-label image with Groq's vision-capable chat API."""
    api_key = os.environ.get("GROQ_API_KEY", "").strip()
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not set. Set it in the terminal before starting NutriScan.")
    if image is None or image.size == 0:
        raise ValueError("The image is empty.")

    ok, encoded = cv2.imencode(".jpg", image, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
    if not ok:
        raise RuntimeError("Could not encode the captured image.")
    image_b64 = base64.b64encode(encoded.tobytes()).decode("ascii")
    prompt = """
Read only the nutrition facts table visible in this image. Return ONLY valid JSON in this shape:
{"product_name":"","serving_size":"","rows":[{"label":"Energy","value":"120 kcal"}],"category":{"label":"High-fat profile","reason":"Fat is relatively prominent in the visible nutrition information."},"recognized_text":"","notes":""}
Include every legible row, including calories/energy, fats and subtypes, carbohydrates and sugars, fibre, protein, salt/sodium, vitamins, minerals, and percentages. Preserve units and printed values. If multiple columns exist, label them (per serving/per 100 g). Never invent or calculate values. Ignore background objects and every other printed area of the pack (ingredient list, allergen text, brand claims, addresses, dates, barcodes). If unclear, say so in notes and omit guessed rows. If no nutrition table is readable, return rows as an empty array and set category.label to "Unable to classify" with a brief reason.

Also classify the food's nutrition profile from the readable label values. Choose one concise category label from these options where supported: "High-fat profile", "High-sugar profile", "High-sodium profile", "Protein-rich profile", "Higher-fibre profile", "More balanced profile", or "Unable to classify". You may use a similarly clear category only if the evidence strongly supports it. In the reason, briefly explain which visible label values support the category; do not invent numbers or calculate missing values. Consider whether values are shown per serving or per 100 g when stated. Do not call a food simply "healthy" or "unhealthy" from one nutrient alone, and do not give medical advice. If the label does not provide enough context to make a reasonable classification, choose "Unable to classify".
"""
    response = requests.post(
        "https://api.groq.com/openai/v1/chat/completions",
        headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        json={
            "model": "qwen/qwen3.8-27b",
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{image_b64}"}}
            ]}],
            "temperature": 0.1,
            "max_completion_tokens": 3000,
            "response_format": {"type": "json_object"}
        },
        timeout=60
    )
    if not response.ok:
        try:
            detail = response.json().get("error", {}).get("message", response.text)
        except (ValueError, AttributeError):
            detail = response.text
        raise RuntimeError(f"Groq API error ({response.status_code}): {detail}")
    try:
        result = json.loads(response.json()["choices"][0]["message"]["content"])
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise RuntimeError("Groq returned an unexpected response format.") from exc

    category_data = result.get("category", {})
    if not isinstance(category_data, dict):
        category_data = {}
    category = {
        "label": str(category_data.get("label", "Unable to classify")).strip()[:80] or "Unable to classify",
        "reason": str(category_data.get("reason", "The visible label did not provide enough information for a confident classification.")).strip()[:400],
    }

    rows = result.get("rows", [])
    if not isinstance(rows, list):
        rows = []
    clean_rows, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            continue
        label, value = str(row.get("label", "")).strip(), str(row.get("value", "")).strip()
        if not label and not value:
            continue
        key = (label.lower(), value.lower())
        if key in seen:
            continue
        seen.add(key)
        clean_rows.append({"label": label[:100] or "Nutrition reading", "value": value[:220] or "Value not clearly readable", "text": f"{label}: {value}".strip(": ")[:320]})
    return {
        "product_name": str(result.get("product_name", "")).strip()[:150],
        "serving_size": str(result.get("serving_size", "")).strip()[:150],
        "category": category,
        "rows": clean_rows[:100],
        "recognized_text": str(result.get("recognized_text", "")).strip()[:12000],
        "notes": str(result.get("notes", "")).strip()[:1000]
    }


# ---------------------------------------------------------------------------
# Automatic nutrition-label detection (used by the live camera overlay)
#
# Two stages:
#   1. Geometry (OpenCV): find dense blocks of text rows. This is cheap but it
#      cannot tell a nutrition table from an ingredient paragraph or any other
#      block of print, so it only proposes candidate shapes.
#   2. Content check (Tesseract): read the frame, keep ONLY rows that look like
#      nutrition-table rows (nutrient word + a number, or a table header such as
#      "Nutrition Facts" / "Per 100 g"), reject ingredient/address/date text, and
#      build the box from those rows. If no nutrition table is found, nothing is
#      returned, so the scanner never locks onto random text.
# ---------------------------------------------------------------------------

# Nutrient vocabulary (tolerant of common OCR slips such as "Prote1n").
_NUTRIENT_RES = {
    "energy": re.compile(r"\b(energy|calori\w*|kcal|kj|cal)\b"),
    "protein": re.compile(r"\bprot\w{0,2}n\w*"),
    "carbs": re.compile(r"\bcarbo?\w*"),
    "sugar": re.compile(r"\bsugars?\b"),
    "fat": re.compile(r"\b(total\s*fat|saturat\w*|trans\s*fat|mono\w*|poly\w*|fats?)\b"),
    "cholesterol": re.compile(r"\bcholest\w*"),
    "sodium": re.compile(r"\b(sodi\w*|salt)\b"),
    "fibre": re.compile(r"\b(fib(re|er)s?|dietary)\b"),
    "micro": re.compile(r"\b(calcium|iron|potassium|magnesium|zinc|vitamin\w*|phosph\w*)\b"),
}
# Table headers / column titles that only appear on a nutrition table.
_HEADER_RE = re.compile(
    r"nutrition(al)?\s*(facts|information|info|value|label|data)?|nutrients?\b|typical\s*values|"
    r"amount\s*per|per\s*100\s*(g|ml)|per\s*serv\w*|serving\s*size|servings?\s*per|"
    r"%\s*(daily|rda|dv|ri)\b|\brda\b|\bdaily\s*value"
)
# Text that belongs to other parts of the pack and must never become part of the box.
_NEGATIVE_RE = re.compile(
    r"ingredient|allergen|manufactur|marketed|mfd|mfg|best\s*before|expir|batch|fssai|\bmrp\b|"
    r"net\s*(wt|weight|qty|quantity|content)|customer|helpline|barcode|www\.|\.com\b|"
    r"storage|directions|e-?mail|^\W*contains"
)
_DIGIT_RE = re.compile(r"\d")

_tesseract_warned = False


def _geometric_label_candidates(frame):
    """Stage 1: propose dense text blocks (normalised boxes) using OpenCV only.

    Returns (candidates, text_items). `candidates` is a list of dicts with a
    normalised box, row_count, coverage and score, best first. `text_items` is
    the number of text-like line components found (0 means there is no text at all).
    """
    if frame is None or frame.size == 0:
        return [], 0

    orig_h, orig_w = frame.shape[:2]
    longest = max(orig_h, orig_w)
    img = frame
    if longest > 800:
        factor = 800.0 / longest
        img = cv2.resize(frame, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    h, w = img.shape[:2]
    if h < 60 or w < 60:
        return [], 0

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = cv2.GaussianBlur(gray, (3, 3), 0)

    # Text strokes = strong local gradients (works for dark and light text).
    grad = cv2.morphologyEx(gray, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    otsu_value, _ = cv2.threshold(grad, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    _, ink = cv2.threshold(grad, max(28, float(otsu_value)), 255, cv2.THRESH_BINARY)

    # Remove long thin lines (table borders, divider rules, package edges).
    h_lines = cv2.morphologyEx(
        ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (max(25, int(w * 0.12)), 1))
    )
    v_lines = cv2.morphologyEx(
        ink, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_RECT, (1, max(25, int(h * 0.10))))
    )
    lines = cv2.dilate(cv2.bitwise_or(h_lines, v_lines), np.ones((3, 3), np.uint8))
    ink = cv2.bitwise_and(ink, cv2.bitwise_not(lines))

    # Characters -> words/rows (horizontal merge only).
    row_kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(7, int(w * 0.022)), 1))
    rows_mask = cv2.morphologyEx(ink, cv2.MORPH_CLOSE, row_kernel)
    count, _, stats, _ = cv2.connectedComponentsWithStats(rows_mask, connectivity=8)

    items = []
    max_text_h = max(10, int(h * 0.09))
    for i in range(1, count):
        x, y, cw, ch, area = stats[i]
        if ch < 4 or ch > max_text_h or cw < 9:
            continue
        if cw / float(ch) < 1.4:
            continue
        if area / float(cw * ch) < 0.22:
            continue
        items.append((int(x), int(y), int(cw), int(ch)))
    if len(items) < 5:
        return [], len(items)

    block_mask = np.zeros((h, w), np.uint8)
    for x, y, cw, ch in items:
        cv2.rectangle(block_mask, (x, y), (x + cw, y + ch), 255, -1)
    text_h = float(np.median([it[3] for it in items]))
    cluster_kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT, (max(9, int(text_h * 3.0)), max(9, int(text_h * 2.6)))
    )
    block_mask = cv2.morphologyEx(block_mask, cv2.MORPH_CLOSE, cluster_kernel)
    contours, _ = cv2.findContours(block_mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    candidates = []
    frame_area = float(w * h)
    for contour in contours:
        bx, by, bw, bh = cv2.boundingRect(contour)
        if bw * bh < frame_area * 0.035 or bw * bh > frame_area * 0.97:
            continue
        aspect = bw / float(bh)
        if aspect < 0.22 or aspect > 4.5:
            continue
        members = [
            it for it in items
            if bx <= it[0] + it[2] / 2.0 <= bx + bw and by <= it[1] + it[3] / 2.0 <= by + bh
        ]
        if len(members) < 5:
            continue

        centers = sorted(it[1] + it[3] / 2.0 for it in members)
        median_h = float(np.median([it[3] for it in members]))
        row_count, last = 1, centers[0]
        for c in centers[1:]:
            if c - last > max(3.0, median_h * 0.6):
                row_count += 1
                last = c
        if row_count < 5:
            continue

        x0 = min(it[0] for it in members)
        y0 = min(it[1] for it in members)
        x1 = max(it[0] + it[2] for it in members)
        y1 = max(it[1] + it[3] for it in members)

        # Pull in the value column (rows lined up with the block, just beside it).
        row_centers = [it[1] + it[3] / 2.0 for it in members]
        member_set = set(members)
        for _ in range(3):
            grew = False
            for it in items:
                if it in member_set:
                    continue
                cy = it[1] + it[3] / 2.0
                if min(abs(cy - rc) for rc in row_centers) > max(3.0, median_h * 0.7):
                    continue
                gap_right, gap_left = it[0] - x1, x0 - (it[0] + it[2])
                if 0 <= gap_right <= (x1 - x0) * 0.5 + 12 or 0 <= gap_left <= (x1 - x0) * 0.5 + 12 \
                        or (it[0] < x1 and it[0] + it[2] > x0):
                    member_set.add(it)
                    members.append(it)
                    x0, x1 = min(x0, it[0]), max(x1, it[0] + it[2])
                    y0, y1 = min(y0, it[1]), max(y1, it[1] + it[3])
                    grew = True
            if not grew:
                break
        tight_area = float((x1 - x0) * (y1 - y0))
        if tight_area <= 0:
            continue
        mass = sum(it[2] * it[3] for it in members)
        coverage = mass / tight_area
        if coverage < 0.10:
            continue

        score = mass * min(1.0, row_count / 10.0) * min(1.0, coverage / 0.30 + 0.4)
        pad_x, pad_y = (x1 - x0) * 0.08 + 6, (y1 - y0) * 0.04 + 4
        bx0, by0 = max(0, x0 - pad_x), max(0, y0 - pad_y)
        bx1, by1 = min(w, x1 + pad_x), min(h, y1 + pad_y)
        candidates.append({
            "x0": bx0 / w, "y0": by0 / h, "x1": bx1 / w, "y1": by1 / h,
            "rows": int(row_count), "coverage": float(coverage), "score": float(score),
        })
    candidates.sort(key=lambda c: c["score"], reverse=True)
    return candidates, len(items)


def _ocr_text_rows(frame):
    """Stage 2a: OCR the frame and group the words into text rows.

    Returns (rows, width, height) in the coordinates of the (resized) image that
    was read. Each row is {"text", "x0", "y0", "x1", "y1", "h"}.
    """
    h0, w0 = frame.shape[:2]
    longest = max(h0, w0)
    # Small print needs pixels: read at ~1280 px on the long side.
    target = 1280.0
    factor = target / longest
    if factor < 1.0:
        img = cv2.resize(frame, None, fx=factor, fy=factor, interpolation=cv2.INTER_AREA)
    elif factor > 1.0:
        img = cv2.resize(frame, None, fx=min(factor, 2.0), fy=min(factor, 2.0), interpolation=cv2.INTER_CUBIC)
    else:
        img = frame
    h, w = img.shape[:2]

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    gray = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(gray)

    data = pytesseract.image_to_data(
        gray, config="--oem 3 --psm 11", output_type=pytesseract.Output.DICT, timeout=12
    )
    words = []
    for i, raw in enumerate(data.get("text", [])):
        text = (raw or "").strip()
        if not text:
            continue
        try:
            conf = float(data["conf"][i])
        except (ValueError, TypeError, KeyError):
            conf = -1.0
        if conf < 25:
            continue
        x, y, ww, hh = (int(data[k][i]) for k in ("left", "top", "width", "height"))
        if hh < 6 or hh > h * 0.12 or ww < 2:
            continue
        words.append({"t": text, "x": x, "y": y, "w": ww, "h": hh, "cy": y + hh / 2.0})
    if len(words) < 4:
        return [], w, h

    med_word_h = float(np.median([wd["h"] for wd in words]))
    gap_limit = max(0.20 * w, 6.0 * med_word_h)   # words further apart than this are different blocks

    words.sort(key=lambda wd: (wd["cy"], wd["x"]))
    rows = []
    for wd in words:
        best_row, best_dy = None, None
        for row in rows:
            tol = max(4.0, 0.55 * row["h"], 0.55 * wd["h"])
            dy = abs(wd["cy"] - row["cy"])
            if dy > tol:
                continue
            gap = max(wd["x"] - row["x1"], row["x0"] - (wd["x"] + wd["w"]), 0)
            if gap > gap_limit:
                continue
            if best_dy is None or dy < best_dy:
                best_row, best_dy = row, dy
        if best_row is None:
            rows.append({
                "words": [wd], "x0": wd["x"], "x1": wd["x"] + wd["w"],
                "y0": wd["y"], "y1": wd["y"] + wd["h"], "cy": wd["cy"], "h": float(wd["h"]),
            })
        else:
            best_row["words"].append(wd)
            best_row["x0"] = min(best_row["x0"], wd["x"])
            best_row["x1"] = max(best_row["x1"], wd["x"] + wd["w"])
            best_row["y0"] = min(best_row["y0"], wd["y"])
            best_row["y1"] = max(best_row["y1"], wd["y"] + wd["h"])
            hs = [x["h"] for x in best_row["words"]]
            best_row["h"] = float(np.median(hs))
            best_row["cy"] = float(np.mean([x["cy"] for x in best_row["words"]]))

    out = []
    for row in rows:
        ordered = sorted(row["words"], key=lambda wd: wd["x"])
        out.append({
            "text": " ".join(wd["t"] for wd in ordered),
            "x0": row["x0"], "y0": row["y0"], "x1": row["x1"], "y1": row["y1"], "h": row["h"],
        })
    out.sort(key=lambda r: r["y0"])
    return out, w, h


def _classify_row(text):
    """Return (kind, nutrient_keys) where kind is 'header', 'nutrient' or None."""
    low = text.lower()
    if _NEGATIVE_RE.search(low):
        return None, []
    keys = [name for name, pattern in _NUTRIENT_RES.items() if pattern.search(low)]
    if _HEADER_RE.search(low):
        return "header", keys
    # A real nutrient row carries a value; ingredient lists ("sugar, palm fat, salt")
    # are comma-separated words without a measured amount.
    if keys and _DIGIT_RE.search(low) and low.count(",") < 2:
        return "nutrient", keys
    # Name-only row such as "Protein" (its value was read as a separate fragment).
    # Only trusted later, and only when it sits inside a table with valued rows.
    if keys and "," not in low and len(low.split()) <= 4 and len(low) <= 28:
        return "label", keys
    return None, []


def _find_nutrition_block(rows, img_w, img_h):
    """Stage 2b: choose the group of rows that forms a nutrition table.

    Returns a dict with pixel box + stats, or None when no nutrition table is visible.
    """
    seeds = []
    for row in rows:
        kind, keys = _classify_row(row["text"])
        if kind:
            seeds.append({**row, "kind": kind, "keys": keys})
    if len(seeds) < 3:
        return None

    heights = [s["h"] for s in seeds]
    h_ref = max(6.0, float(np.median(heights)))
    max_gap = h_ref * 4.5        # blank space allowed between consecutive table rows

    # Group seed rows that are stacked on top of each other (one table = one group).
    seeds.sort(key=lambda s: s["y0"])
    groups = []
    for seed in seeds:
        placed = False
        for group in groups:
            overlap = min(group["x1"], seed["x1"]) - max(group["x0"], seed["x0"])
            narrower = max(1.0, min(group["x1"] - group["x0"], seed["x1"] - seed["x0"]))
            near = seed["y0"] - group["y1"] <= max_gap
            # Allow loose horizontal overlap: label and value columns sit at different x.
            if near and overlap >= -0.25 * img_w and overlap / narrower >= -1.0:
                group["rows"].append(seed)
                group["x0"] = min(group["x0"], seed["x0"])
                group["x1"] = max(group["x1"], seed["x1"])
                group["y0"] = min(group["y0"], seed["y0"])
                group["y1"] = max(group["y1"], seed["y1"])
                placed = True
                break
        if not placed:
            groups.append({
                "rows": [seed], "x0": seed["x0"], "x1": seed["x1"],
                "y0": seed["y0"], "y1": seed["y1"],
            })

    best, best_score = None, 0.0
    for group in groups:
        valued = [r for r in group["rows"] if r["kind"] in ("header", "nutrient")]
        nutrient_rows = sum(1 for r in group["rows"] if r["kind"] == "nutrient")
        has_header = any(r["kind"] == "header" for r in group["rows"])
        trusted = nutrient_rows >= 2
        keys = set()
        for r in (group["rows"] if trusted else valued):
            keys.update(r["keys"])
        if not trusted:
            group["rows"] = valued
        if trusted:
            nutrient_rows += sum(1 for r in group["rows"] if r["kind"] == "label")
        # Must really look like a nutrition table: several different nutrients, or a
        # table header plus at least two nutrient rows.
        if not (len(keys) >= 3 or (has_header and len(keys) >= 2 and nutrient_rows >= 2)):
            continue
        group_h = group["y1"] - group["y0"]
        if group_h <= 0 or (group["x1"] - group["x0"]) <= 0:
            continue
        score = len(keys) * 10 + nutrient_rows * 3 + (8 if has_header else 0)
        if score > best_score:
            best_score = score
            best = {**group, "keys": keys, "has_header": has_header, "nutrient_rows": nutrient_rows}
    if best is None:
        return None

    # Pull in value-only rows (e.g. "12 g  4%") lying inside the table's vertical span,
    # but never ingredient / address / date rows.
    x0, y0, x1, y1 = best["x0"], best["y0"], best["x1"], best["y1"]
    margin_x = 0.18 * img_w
    seed_ids = {id(r) for r in best["rows"]}
    row_total = len(best["rows"])
    for row in rows:
        if id(row) in seed_ids or any(row["text"] == r["text"] and row["y0"] == r["y0"] for r in best["rows"]):
            continue
        cy = (row["y0"] + row["y1"]) / 2.0
        if not (y0 - h_ref <= cy <= y1 + h_ref):
            continue
        if row["x1"] < x0 - margin_x or row["x0"] > x1 + margin_x:
            continue
        low = row["text"].lower()
        if _NEGATIVE_RE.search(low) or low.count(",") >= 2:
            continue
        if not _DIGIT_RE.search(low) and len(low) > 14:
            continue            # plain prose, not a value cell
        x0, x1 = min(x0, row["x0"]), max(x1, row["x1"])
        y0, y1 = min(y0, row["y0"]), max(y1, row["y1"])
        row_total += 1

    return {
        "x0": x0, "y0": y0, "x1": x1, "y1": y1, "h_ref": h_ref,
        "rows": row_total, "keys": sorted(best["keys"]), "has_header": best["has_header"],
    }


def detect_label_region(frame):
    """Find the nutrition table in a camera frame (and nothing else).

    Returns normalised coordinates (0..1) so the browser can draw the box on top
    of the video at any size.
    """
    empty = {"found": False, "box": None, "confidence": 0.0, "rows": 0}
    if frame is None or frame.size == 0:
        return empty

    candidates, text_items = _geometric_label_candidates(frame)
    if text_items < 5:
        return empty          # no text in view: skip the (slower) OCR check

    global _tesseract_warned
    try:
        rows, img_w, img_h = _ocr_text_rows(frame)
    except Exception as exc:    # Tesseract missing / timed out
        if not _tesseract_warned:
            print("Content-aware label detection unavailable, using shape-only detection:", exc)
            _tesseract_warned = True
        if not candidates:
            return empty
        c = candidates[0]
        return {
            "found": True,
            "box": {"x": round(c["x0"], 4), "y": round(c["y0"], 4),
                    "w": round(c["x1"] - c["x0"], 4), "h": round(c["y1"] - c["y0"], 4)},
            "confidence": 0.3, "rows": c["rows"], "verified": False,
        }

    block = _find_nutrition_block(rows, img_w, img_h) if rows else None
    if block is None:
        return empty

    x0, y0, x1, y1, h_ref = block["x0"], block["y0"], block["x1"], block["y1"], block["h_ref"]
    pad_x = max((x1 - x0) * 0.04, h_ref * 1.2)
    pad_y = max((y1 - y0) * 0.04, h_ref * 1.0)
    px0, py0 = max(0.0, x0 - pad_x), max(0.0, y0 - pad_y)
    px1, py1 = min(float(img_w), x1 + pad_x), min(float(img_h), y1 + pad_y)
    nx0, ny0, nx1, ny1 = px0 / img_w, py0 / img_h, px1 / img_w, py1 / img_h

    # Snap to the printed table border when a shape candidate wraps the verified rows
    # closely (keeps the frame of the table, but never swallows neighbouring text).
    own_area = (nx1 - nx0) * (ny1 - ny0)
    snap = None
    for c in candidates:
        cx0, cy0, cx1, cy1 = c["x0"], c["y0"], c["x1"], c["y1"]
        tol = 0.01
        contains = cx0 <= nx0 + tol and cy0 <= ny0 + tol and cx1 >= nx1 - tol and cy1 >= ny1 - tol
        c_area = (cx1 - cx0) * (cy1 - cy0)
        if contains and c_area <= own_area * 1.6 and (snap is None or c_area < snap[0]):
            snap = (c_area, cx0, cy0, cx1, cy1)
    if snap:
        nx0, ny0, nx1, ny1 = snap[1], snap[2], snap[3], snap[4]

    keys_found = len(block["keys"])
    confidence = min(1.0, keys_found / 6.0) * 0.6 + min(1.0, block["rows"] / 8.0) * 0.4
    return {
        "found": True,
        "box": {"x": round(nx0, 4), "y": round(ny0, 4), "w": round(nx1 - nx0, 4), "h": round(ny1 - ny0, 4)},
        "confidence": round(float(confidence), 3),
        "rows": int(block["rows"]),
        "nutrients": block["keys"],
        "verified": True,
    }


# ---------------------------------------------------------------------------
# NEW: nutrition score (0-100) built from the rows that were already extracted
# ---------------------------------------------------------------------------
# The method follows the logic of the public Nutri-Score algorithm (points for
# energy, sugars, saturated fat and sodium; credit for fibre and protein) and maps
# the result onto 0-100. It is an informational estimate, not an official grade.

_ENERGY_KJ = [335, 670, 1005, 1340, 1675, 2010, 2345, 2680, 3015, 3350]
_SUGAR_G = [4.5, 9, 13.5, 18, 22.5, 27, 31, 36, 40, 45]
_SATFAT_G = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
_SODIUM_MG = [90, 180, 270, 360, 450, 540, 630, 720, 810, 900]
_FIBRE_G = [0.9, 1.9, 2.8, 3.7, 4.7]
_PROTEIN_G = [1.6, 3.2, 4.8, 6.4, 8.0]

_NUM_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(kcal|cal|kj|mg|mcg|µg|μg|ug|gm|g|ml|%)?", re.IGNORECASE)


def _points(value, thresholds):
    return sum(1 for t in thresholds if value > t)


def _clean_numbers(text):
    text = str(text).lower().replace("\u2013", "-").replace("\u2014", "-")
    text = re.sub(r"(\d),(\d{3})(?!\d)", r"\1\2", text)   # 1,200 -> 1200
    return re.sub(r"(\d),(\d)", r"\1.\2", text)            # 1,5 -> 1.5


def _nutrient_key(label):
    """Map a printed row label to the nutrient we score (or None)."""
    l = re.sub(r"[^a-z ]", " ", str(label).lower())
    l = re.sub(r"\s+", " ", l).strip()
    if not l:
        return None
    if "added" in l and "sugar" in l:
        return None
    if "from fat" in l:
        return None
    if re.search(r"\b(trans|cholesterol|polyunsat|monounsat|unsaturated)", l):
        return None
    if "saturat" in l:
        return "satfat"
    if "sugar" in l:
        return "sugar"
    if "fibre" in l or "fiber" in l:
        return "fibre"
    if "protein" in l:
        return "protein"
    if "sodium" in l:
        return "sodium"
    if re.search(r"\bsalt\b", l):
        return "salt"
    if re.search(r"\b(energy|calories|kcal)\b", l):
        return "energy"
    if re.search(r"\b(total )?fat\b", l) and "fatty" not in l:
        return "fat"
    return None


def _serving_grams(serving_text):
    text = _clean_numbers(serving_text)
    m = re.search(r"(\d+(?:\.\d+)?)\s*(?:g|gm|ml)\b", text)
    if m:
        grams = float(m.group(1))
        if 0 < grams <= 1000:
            return grams
    return None


def _row_basis(text):
    t = text.lower()
    if re.search(r"100\s*(?:g|gm|ml)\b", t):
        return "per100"
    if re.search(r"serv|portion|per\s*(?:pack|piece|biscuit|bar|can|bottle)", t):
        return "serving"
    return None


def _first_value(key, value_text):
    """Return the first usable reading for this nutrient in the nutrient's own unit."""
    text = _clean_numbers(value_text)
    tokens = [(float(n), (u or "").lower()) for n, u in _NUM_RE.findall(text)]
    if not tokens:
        return None
    if key == "energy":
        for number, unit in tokens:
            if unit == "kcal" or unit == "cal":
                return number
        for number, unit in tokens:
            if unit == "kj":
                return number / 4.184
        number, unit = tokens[0]
        return number if unit in ("", "kcal", "cal") else None
    for number, unit in tokens:
        if unit == "%":
            continue
        if key == "sodium":
            if unit == "mg":
                return number
            if unit in ("g", "gm"):
                return number * 1000.0
            if unit == "":
                return number          # label printed "Sodium 120" – assume mg
            continue
        if key == "salt":
            if unit in ("g", "gm", ""):
                return number
            if unit == "mg":
                return number / 1000.0
            continue
        if unit in ("g", "gm", ""):
            return number
        if unit == "mg" and key in ("fibre", "protein", "sugar", "satfat", "fat"):
            return number / 1000.0
    return None


def _grade_for(score):
    if score >= 80:
        return "A", "Excellent", "#2e8b3d"
    if score >= 65:
        return "B", "Good", "#7fae2f"
    if score >= 50:
        return "C", "Average", "#e0a820"
    if score >= 35:
        return "D", "Poor", "#e9822b"
    return "E", "Very poor", "#d4433a"


def compute_nutrition_score(rows, serving_size="", context_text=""):
    """Score the scanned label from 0-100 (higher = more favourable)."""
    candidates = {}   # nutrient -> {"per100": v, "serving": v, "plain": v}
    ctx = (context_text or "").lower() + " " + " ".join(
        f"{r.get('label', '')} {r.get('value', '')}" for r in rows
    ).lower()

    for row in rows or []:
        label, value = str(row.get("label", "")), str(row.get("value", ""))
        key = _nutrient_key(label)
        if not key:
            continue
        reading = _first_value(key, value)
        if reading is None:
            continue
        slot = _row_basis(f"{label} {value}") or "plain"
        candidates.setdefault(key, {}).setdefault(slot, reading)

    serving_g = _serving_grams(serving_size)
    if not serving_g:
        m = re.search(r"serving size[^\n]{0,30}?(\d+(?:\.\d+)?)\s*(?:g|gm|ml)\b",
                      _clean_numbers(context_text or ""))
        serving_g = float(m.group(1)) if m else None

    # Work out what an untagged column means on this label.
    mentions_100 = bool(re.search(r"per\s*100\s*(?:g|gm|ml)\b", ctx))
    mentions_serving = bool(re.search(r"per\s*(?:serv|portion)|amount per", ctx))
    if mentions_100 and not mentions_serving:
        plain_basis = "per100"
    elif mentions_serving and not mentions_100:
        plain_basis = "serving"
    elif mentions_100 and mentions_serving:
        first_100 = re.search(r"per\s*100\s*(?:g|gm|ml)\b", ctx).start()
        first_serv = re.search(r"per\s*(?:serv|portion)|amount per", ctx).start()
        plain_basis = "per100" if first_100 <= first_serv else "serving"
    elif "nutrition facts" in ctx and serving_g:
        plain_basis = "serving"
    else:
        plain_basis = "asis"

    notes, values, basis_used = [], {}, set()
    for key, slots in candidates.items():
        if "per100" in slots:
            values[key] = slots["per100"]
            basis_used.add("per100")
            continue
        raw, slot = None, None
        if "serving" in slots:
            raw, slot = slots["serving"], "serving"
        elif "plain" in slots:
            raw, slot = slots["plain"], plain_basis
        if raw is None:
            continue
        if slot == "serving":
            if serving_g:
                values[key] = raw * 100.0 / serving_g
                basis_used.add("converted")
            else:
                values[key] = raw
                basis_used.add("asis")
        else:
            values[key] = raw
            basis_used.add("per100" if slot == "per100" else "asis")

    # Fold salt into sodium (1 g salt ~ 400 mg sodium).
    if "sodium" not in values and "salt" in values:
        values["sodium"] = values["salt"] * 400.0
        notes.append("Sodium estimated from salt (1 g salt ≈ 400 mg sodium).")

    # Plausibility: values per 100 g cannot exceed 100 g / ~900 kcal.
    for key in ("sugar", "satfat", "fat", "fibre", "protein"):
        if key in values and values[key] > 100:
            del values[key]
    if values.get("energy", 0) > 950:
        del values["energy"]
    if values.get("sodium", 0) > 40000:
        del values["sodium"]

    used_fat_proxy = False
    if "satfat" not in values and "fat" in values:
        values["satfat"] = values["fat"] / 3.0
        used_fat_proxy = True
        notes.append("Saturated fat is not on the label, so about one third of total fat was used as a proxy.")

    limit_keys = ("energy", "sugar", "satfat", "sodium")
    found_limits = [k for k in limit_keys if k in values]
    if len(found_limits) < 3:
        return {
            "available": False,
            "reason": "Not enough readable nutrients to score this label. Energy, sugars, saturated fat (or total fat) "
                      "and sodium (or salt) are needed – try a tighter crop or better lighting.",
        }

    energy_pts = _points(values["energy"] * 4.184, _ENERGY_KJ) if "energy" in values else 0
    sugar_pts = _points(values["sugar"], _SUGAR_G) if "sugar" in values else 0
    sat_pts = _points(values["satfat"], _SATFAT_G) if "satfat" in values else 0
    sodium_pts = _points(values["sodium"], _SODIUM_MG) if "sodium" in values else 0
    fibre_pts = _points(values.get("fibre", 0.0), _FIBRE_G)
    protein_pts = _points(values.get("protein", 0.0), _PROTEIN_G)

    negative = energy_pts + sugar_pts + sat_pts + sodium_pts
    protein_counted = negative < 11
    positive = fibre_pts + (protein_pts if protein_counted else 0)
    if not protein_counted and protein_pts:
        notes.append("Protein is not credited because the 'limit' points are high (as in the Nutri-Score method).")

    raw = negative - positive
    score = float(np.interp(raw, [-10, -1, 2, 10, 18, 40], [100, 80, 65, 50, 35, 0]))
    score = int(round(max(0.0, min(100.0, score))))
    grade, verdict, color = _grade_for(score)

    def comp(key, label, amount, unit, pts, max_pts, kind, counted=True, found=True):
        sub = (1 - pts / float(max_pts)) * 100 if kind == "limit" else pts / float(max_pts) * 100
        return {
            "key": key, "label": label, "kind": kind,
            "value": (f"{amount:.0f} {unit}" if amount >= 10 else f"{amount:.1f} {unit}") if found else "not found",
            "amount": round(amount, 2), "points": pts, "max_points": max_pts,
            "sub_score": int(round(sub)), "counted": counted, "found": found,
        }

    components = [
        comp("energy", "Energy", values.get("energy", 0.0), "kcal", energy_pts, 10, "limit", found="energy" in values),
        comp("sugar", "Sugars", values.get("sugar", 0.0), "g", sugar_pts, 10, "limit", found="sugar" in values),
        comp("satfat", "Saturated fat" + (" (est.)" if used_fat_proxy else ""), values.get("satfat", 0.0), "g",
             sat_pts, 10, "limit", found="satfat" in values),
        comp("sodium", "Sodium", values.get("sodium", 0.0), "mg", sodium_pts, 10, "limit", found="sodium" in values),
        comp("fibre", "Fibre", values.get("fibre", 0.0), "g", fibre_pts, 5, "benefit", found="fibre" in values),
        comp("protein", "Protein", values.get("protein", 0.0), "g", protein_pts, 5, "benefit",
             counted=protein_counted, found="protein" in values),
    ]
    missing = [c["label"] for c in components if not c["found"]]
    if missing:
        notes.append("Not found on the scan (counted as zero): " + ", ".join(missing) + ".")

    if "converted" in basis_used:
        basis = f"per 100 g (converted from the per-serving values, serving size ≈ {serving_g:g} g)"
    elif basis_used == {"per100"} or "per100" in basis_used and "asis" not in basis_used:
        basis = "per 100 g / 100 ml"
    else:
        basis = "values as printed (the label basis could not be confirmed)"
        notes.append("Could not confirm whether the values are per 100 g or per serving – they were scored as printed.")

    notes.append("Informational estimate based on the Nutri-Score method for general foods. "
                 "Drinks, oils and cheese are rated differently, and it is not medical advice.")
    return {
        "available": True,
        "score": score, "grade": grade, "verdict": verdict, "color": color,
        "basis": basis, "components": components, "notes": notes,
        "limit_points": negative, "benefit_points": positive,
    }


def safe_nutrition_score(rows, serving_size="", context_text=""):
    """Never let scoring problems break an otherwise successful scan."""
    try:
        return compute_nutrition_score(rows, serving_size, context_text)
    except Exception as exc:
        print("Nutrition score failed:", exc)
        return {"available": False, "reason": "The score could not be calculated for this scan."}


@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/detect", methods=["POST"])
def detect():
    """Live label detection for the camera overlay (lightweight, OpenCV only)."""
    uploaded = request.files.get("image")
    if not uploaded:
        return jsonify({"found": False, "error": "No frame was uploaded."}), 400
    frame = cv2.imdecode(np.frombuffer(uploaded.read(), np.uint8), cv2.IMREAD_COLOR)
    if frame is None:
        return jsonify({"found": False, "error": "Could not read the frame."}), 400
    try:
        return jsonify(detect_label_region(frame))
    except Exception as exc:
        print("Label detection failed:", exc)
        return jsonify({"found": False, "error": "Label detection failed."}), 500


@app.route("/scan", methods=["POST"])
def scan():
    # The browser sends the captured crop (recommended) or the full camera frame.
    uploaded = request.files.get("image")
    if uploaded:
        file_bytes = np.frombuffer(uploaded.read(), np.uint8)
        frame = cv2.imdecode(file_bytes, cv2.IMREAD_COLOR)
        if frame is None:
            return jsonify({
                "text": "",
                "rows": [],
                "ai_used": False,
                "error": "Could not read the uploaded image. Please capture it again.",
            }), 400
    else:
        return jsonify({
            "text": "",
            "rows": [],
            "ai_used": False,
            "error": "No image was uploaded. Capture a frame or select a crop and try again.",
        }), 400

    # OCR runs locally as a fallback and provides text even if the API is unavailable.
    ocr_text = run_ocr(frame)
    try:
        ai_result = analyze_with_groq(frame)
        rows = ai_result["rows"]
        recognized_text = ai_result["recognized_text"] or ocr_text
        details = []
        if ai_result["product_name"]:
            details.append(f"Product: {ai_result['product_name']}")
        if ai_result["serving_size"]:
            details.append(f"Serving size: {ai_result['serving_size']}")
        if ai_result["notes"]:
            details.append(f"AI note: {ai_result['notes']}")
        if recognized_text:
            details.append(recognized_text)
        full_text = "\n".join(details) if details else "AI could not read clear text from this image."

        error = ""
        if not rows:
            error = "AI could not identify clear nutrient rows. Try a tighter crop, better lighting, or a straighter angle."
        elif ai_result["notes"]:
            error = f"AI scan complete. Please verify the label. Note: {ai_result['notes']}"
        else:
            error = "AI scan complete. Please verify all values against the original packaging."

        return jsonify({
            "text": full_text,
            "rows": rows,
            "ai_used": True,
            "product_name": ai_result["product_name"],
            "serving_size": ai_result["serving_size"],
            "category": ai_result["category"],
            "score": safe_nutrition_score(rows, ai_result["serving_size"], full_text),
            "error": error,
        })

    except Exception as exc:
        print("Groq analysis failed; using OCR fallback:", exc)
        rows = extract_dynamic_rows(ocr_text)
        if not os.environ.get("GROQ_API_KEY", "").strip():
            message = "Groq API key not configured; showing OCR-only results. Set GROQ_API_KEY to enable AI."
        else:
            message = f"AI scan failed; showing OCR-only results. {str(exc)[:300]}"
        return jsonify({
            "text": ocr_text,
            "rows": rows,
            "ai_used": False,
            "score": safe_nutrition_score(rows, "", ocr_text),
            "error": message if ocr_text else message + " No readable OCR text was found; try a tighter crop and better lighting.",
        })


# ---- NutriScan Smart Basket (separate module; reuses run_ocr / analyze_with_groq above) ----
import sys as _sys
import smart_basket
smart_basket.register(app, scanner=_sys.modules[__name__])


if __name__ == "__main__":
    app.run(debug=False, threaded=True)
