from pathlib import Path

app_dir = Path(r"D:\CLIP\app")

globals_css = r'''@import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');

@tailwind base;
@tailwind components;
@tailwind utilities;

:root {
  --canvas: #f4f5f7;
  --surface: #ffffff;
  --surface-subtle: #f8f9fb;
  --surface-pill: #eef0f4;
  --border: #e6e8ec;
  --border-strong: #d1d5db;
  --ink: #111827;
  --ink-secondary: #4b5563;
  --ink-muted: #6b7280;
  --ink-dim: #9ca3af;
  --primary: #18181b;
  --primary-hover: #27272a;
  --emerald-bg: #ecfdf5;
  --emerald-text: #059669;
  --emerald-border: #a7f3d0;
  --indigo-bg: #eef2ff;
  --indigo-text: #4f46e5;
  --amber-bg: #fffbeb;
  --amber-text: #d97706;
  --shadow-card: 0 1px 3px rgba(16, 24, 40, 0.03), 0 1px 2px rgba(16, 24, 40, 0.02);
  --shadow-float: 0 10px 25px -5px rgba(16, 24, 40, 0.08), 0 4px 10px -2px rgba(16, 24, 40, 0.03);
}

* {
  box-sizing: border-box;
}

html,
body {
  margin: 0;
  padding: 0;
  background: var(--canvas);
  color: var(--ink);
  font-family: 'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
  -webkit-font-smoothing: antialiased;
  font-size: 14px;
  line-height: 1.5;
}

button,
input,
select,
textarea {
  font: inherit;
  color: inherit;
}

button {
  cursor: pointer;
}

/* App Layout */
.crm-shell {
  display: flex;
  min-height: 100vh;
  background: var(--canvas);
}

/* Clean White Sidebar */
.sidebar {
  width: 244px;
  flex-shrink: 0;
  background: var(--surface);
  border-right: 1px solid var(--border);
  display: flex;
  flex-direction: column;
  padding: 22px 16px;
  position: sticky;
  top: 0;
  height: 100vh;
}

.brand-box {
  display: flex;
  align-items: center;
  gap: 11px;
  background: transparent;
  border: none;
  padding: 4px 8px 24px;
  text-align: left;
}

.brand-icon {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: var(--primary);
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.brand-copy {
  display: flex;
  flex-direction: column;
}

.brand-copy strong {
  font-size: 15.5px;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--ink);
  line-height: 1.15;
}

.brand-copy span {
  font-size: 11.5px;
  color: var(--ink-muted);
}

.nav-section-label {
  font-size: 11px;
  font-weight: 600;
  color: var(--ink-dim);
  padding: 0 10px 8px;
  letter-spacing: 0.02em;
}

.nav-stack {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
}

.nav-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 12px;
  border-radius: 11px;
  border: none;
  background: transparent;
  color: var(--ink-muted);
  font-size: 13.5px;
  font-weight: 500;
  transition: all 0.15s ease;
  text-align: left;
}

.nav-item:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

.nav-item.active {
  background: var(--surface-pill);
  color: var(--ink);
  font-weight: 600;
}

.nav-count {
  margin-left: auto;
  font-size: 11.5px;
  font-weight: 600;
  padding: 1px 8px;
  border-radius: 99px;
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--border);
}

.sidebar-foot {
  padding-top: 14px;
  border-top: 1px solid var(--border);
}

.engine-pill {
  display: flex;
  align-items: center;
  gap: 9px;
  padding: 10px 12px;
  border-radius: 12px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-secondary);
}

.status-indicator {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--ink-dim);
  flex-shrink: 0;
}

.status-indicator.online {
  background: var(--emerald-text);
}

.status-indicator.offline {
  background: var(--amber-text);
}

/* Main Workspace */
.workspace-area {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}

.topbar {
  height: 64px;
  padding: 0 32px;
  background: rgba(244, 245, 247, 0.85);
  backdrop-filter: blur(8px);
  border-bottom: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  position: sticky;
  top: 0;
  z-index: 15;
}

.topbar-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.mobile-menu-btn {
  display: none;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 9px;
  padding: 7px;
  color: var(--ink);
}

.crumb-trail {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--ink-muted);
}

.crumb-trail strong {
  color: var(--ink);
  font-weight: 600;
}

.topbar-right {
  display: flex;
  align-items: center;
  gap: 10px;
}

.content-wrap {
  width: 100%;
  max-width: 1260px;
  margin: 0 auto;
  padding: 26px 32px 56px;
}

.header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 22px;
}

.header-row h1 {
  margin: 0;
  font-size: 23px;
  font-weight: 700;
  letter-spacing: -0.025em;
  color: var(--ink);
}

.header-row p {
  margin: 3px 0 0;
  font-size: 13.5px;
  color: var(--ink-muted);
}

/* Alert Banner */
.alert-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px 16px;
  border-radius: 12px;
  background: var(--surface);
  border: 1px solid var(--border);
  box-shadow: var(--shadow-card);
  font-size: 13px;
  color: var(--ink);
  margin-bottom: 20px;
}

.alert-card span {
  flex: 1;
}

.alert-card button {
  background: transparent;
  border: none;
  color: var(--ink-muted);
  display: inline-flex;
  padding: 4px;
  border-radius: 6px;
}

.alert-card button:hover {
  background: var(--surface-subtle);
  color: var(--ink);
}

/* Top KPI Metrics Strip (Ronas IT CRM style) */
.kpi-strip {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 20px;
}

.kpi-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 16px 18px;
  box-shadow: var(--shadow-card);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kpi-top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--ink-muted);
  font-size: 12.5px;
  font-weight: 500;
}

.kpi-icon {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-secondary);
}

.kpi-bottom {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 8px;
}

.kpi-bottom strong {
  font-size: 19px;
  font-weight: 700;
  letter-spacing: -0.02em;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.pill-tag {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 99px;
  background: var(--surface-pill);
  color: var(--ink-secondary);
}

.pill-tag.green {
  background: var(--emerald-bg);
  color: var(--emerald-text);
}

.pill-tag.indigo {
  background: var(--indigo-bg);
  color: var(--indigo-text);
}

.pill-tag.amber {
  background: var(--amber-bg);
  color: var(--amber-text);
}

/* Dashboard Two-Column Grid */
.board-grid {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(0, 1fr);
  gap: 18px;
  align-items: start;
}

.stack-col {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

/* White Surface Card */
.white-card {
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 20px 22px;
  box-shadow: var(--shadow-card);
}

.card-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

.card-head h2 {
  margin: 0;
  font-size: 15.5px;
  font-weight: 650;
  letter-spacing: -0.015em;
  color: var(--ink);
}

.card-head p {
  margin: 2px 0 0;
  font-size: 12.5px;
  color: var(--ink-muted);
}

/* Segmented Pill Control */
.seg-control {
  display: inline-flex;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 3px;
  gap: 2px;
}

.seg-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 6px 12px;
  border-radius: 8px;
  border: none;
  background: transparent;
  color: var(--ink-muted);
  font-size: 12.5px;
  font-weight: 500;
  transition: all 0.15s;
}

.seg-btn:hover {
  color: var(--ink);
}

.seg-btn.active {
  background: var(--surface);
  color: var(--ink);
  font-weight: 600;
  box-shadow: 0 1px 2px rgba(16, 24, 40, 0.06);
}

/* Input Bar */
.search-input-wrap {
  display: flex;
  align-items: center;
  gap: 8px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 11px;
  padding: 5px 5px 5px 14px;
  transition: border-color 0.15s, background 0.15s;
}

.search-input-wrap:focus-within {
  background: var(--surface);
  border-color: var(--ink);
}

.search-input-wrap input {
  flex: 1;
  min-width: 0;
  background: transparent;
  border: none;
  outline: none;
  font-size: 13.5px;
  color: var(--ink);
}

.search-input-wrap input::placeholder {
  color: var(--ink-dim);
}

.drop-area {
  border: 1.5px dashed var(--border-strong);
  background: var(--surface-subtle);
  border-radius: 12px;
  padding: 20px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 14px;
  transition: border-color 0.15s, background 0.15s;
}

.drop-area:hover {
  border-color: var(--ink);
  background: var(--surface);
}

/* Embedded Video Preview */
.preview-box {
  margin-top: 14px;
  border-radius: 12px;
  overflow: hidden;
  border: 1px solid var(--border);
  background: var(--surface-subtle);
}

.preview-frame {
  width: 100%;
  aspect-ratio: 16 / 9;
  background: #0f172a;
}

.preview-frame iframe,
.preview-frame video {
  width: 100%;
  height: 100%;
  border: none;
  display: block;
}

.preview-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 14px;
  background: var(--surface);
  border-top: 1px solid var(--border);
}

.preview-footer b {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.preview-footer small {
  font-size: 12px;
  color: var(--ink-muted);
}

/* Buttons */
.btn-dark {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  background: var(--primary);
  color: #ffffff;
  border: none;
  border-radius: 10px;
  padding: 9px 16px;
  font-size: 13px;
  font-weight: 600;
  transition: background 0.15s, opacity 0.15s;
}

.btn-dark:hover:not(:disabled) {
  background: var(--primary-hover);
}

.btn-dark:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.btn-outline {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 7px;
  background: var(--surface);
  color: var(--ink);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 7px 13px;
  font-size: 12.5px;
  font-weight: 600;
  transition: background 0.15s, border-color 0.15s;
}

.btn-outline:hover:not(:disabled) {
  background: var(--surface-subtle);
  border-color: var(--border-strong);
}

.btn-outline:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.btn-ghost-icon {
  background: transparent;
  border: none;
  color: var(--ink-muted);
  padding: 5px;
  border-radius: 7px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
}

.btn-ghost-icon:hover {
  background: var(--surface-pill);
  color: var(--ink);
}

/* Mode Grid */
.mode-cards {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}

.mode-option {
  display: flex;
  align-items: flex-start;
  gap: 11px;
  padding: 12px 13px;
  border-radius: 12px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  text-align: left;
  transition: all 0.15s;
}

.mode-option:hover {
  background: var(--surface);
  border-color: var(--border-strong);
}

.mode-option.active {
  background: var(--surface);
  border-color: var(--ink);
  box-shadow: 0 0 0 1px var(--ink);
}

.mode-badge {
  width: 30px;
  height: 30px;
  border-radius: 8px;
  background: var(--surface);
  border: 1px solid var(--border);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--ink-secondary);
  flex-shrink: 0;
}

.mode-option.active .mode-badge {
  background: var(--primary);
  border-color: var(--primary);
  color: #ffffff;
}

.mode-option b {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.mode-option small {
  display: block;
  font-size: 11.5px;
  color: var(--ink-muted);
  line-height: 1.35;
  margin-top: 1px;
}

/* Form Controls */
.form-row-3 {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 10px;
  margin-bottom: 16px;
}

.input-field {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.input-field label {
  font-size: 12px;
  font-weight: 500;
  color: var(--ink-secondary);
}

.input-field select,
.input-field input,
.srt-editor {
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  border-radius: 10px;
  padding: 8px 11px;
  font-size: 13px;
  color: var(--ink);
  outline: none;
  transition: border-color 0.15s, background 0.15s;
}

.input-field select:focus,
.input-field input:focus,
.srt-editor:focus {
  background: var(--surface);
  border-color: var(--ink);
}

.srt-editor {
  width: 100%;
  min-height: 310px;
  resize: vertical;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 12.5px;
  line-height: 1.55;
}

/* CRM-Style Pipeline Clip Rows */
.pipeline-list {
  display: flex;
  flex-direction: column;
  gap: 9px;
}

.pipeline-row {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 12px 14px;
  border-radius: 12px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  transition: all 0.15s;
}

.pipeline-row:hover {
  background: var(--surface);
  border-color: var(--border-strong);
  box-shadow: var(--shadow-card);
}

.duration-chip {
  font-variant-numeric: tabular-nums;
  font-size: 11.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  background: var(--surface);
  border: 1px solid var(--border);
  padding: 4px 9px;
  border-radius: 8px;
  flex-shrink: 0;
}

.row-details {
  flex: 1;
  min-width: 0;
}

.row-details b {
  display: block;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.row-details small {
  display: block;
  font-size: 12px;
  color: var(--ink-muted);
  margin-top: 2px;
}

/* Empty State */
.empty-panel {
  border: 1px dashed var(--border-strong);
  border-radius: 14px;
  padding: 40px 20px;
  text-align: center;
  background: var(--surface-subtle);
}

.empty-badge {
  width: 40px;
  height: 40px;
  border-radius: 11px;
  background: var(--surface);
  border: 1px solid var(--border);
  color: var(--ink-secondary);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 10px;
  box-shadow: var(--shadow-card);
}

.empty-panel h3 {
  margin: 0 0 4px;
  font-size: 14.5px;
  font-weight: 650;
  color: var(--ink);
}

.empty-panel p {
  margin: 0 auto;
  font-size: 12.5px;
  color: var(--ink-muted);
  max-width: 310px;
}

/* Editor View */
.editor-split {
  display: grid;
  grid-template-columns: minmax(0, 1.15fr) minmax(0, 0.85fr);
  gap: 20px;
  align-items: start;
}

.editor-canvas {
  background: #eceef2;
  border: 1px solid var(--border);
  border-radius: 16px;
  padding: 26px;
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 460px;
}

.video-viewport {
  position: relative;
  width: 100%;
  max-width: 265px;
  aspect-ratio: 9 / 16;
  background: #0f172a;
  border-radius: 14px;
  overflow: hidden;
  border: 1px solid rgba(17, 24, 39, 0.15);
  box-shadow: var(--shadow-float);
}

.video-viewport.r-1-1 {
  max-width: 350px;
  aspect-ratio: 1 / 1;
}

.video-viewport.r-16-9 {
  max-width: 100%;
  aspect-ratio: 16 / 9;
}

.video-viewport video,
.video-viewport iframe {
  width: 100%;
  height: 100%;
  object-fit: cover;
  border: none;
}

.live-caption {
  position: absolute;
  left: 12px;
  right: 12px;
  bottom: 18px;
  text-align: center;
  font-size: 12.5px;
  font-weight: 600;
  padding: 7px 10px;
  border-radius: 8px;
  background: rgba(17, 24, 39, 0.82);
  color: #ffffff;
  pointer-events: none;
}

.ratio-switch {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 7px;
}

.ratio-switch button {
  padding: 8px;
  border-radius: 9px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--ink-secondary);
  transition: all 0.15s;
}

.ratio-switch button.active {
  background: var(--primary);
  border-color: var(--primary);
  color: #ffffff;
}

.trim-inputs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
}

.template-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}

.template-box {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 18px;
  background: var(--surface);
  border: 1px solid var(--border);
  border-radius: 14px;
  box-shadow: var(--shadow-card);
  text-align: left;
  transition: all 0.15s;
}

.template-box:hover {
  border-color: var(--border-strong);
}

.template-box.active {
  border-color: var(--ink);
  box-shadow: 0 0 0 1px var(--ink);
}

.template-icon {
  width: 42px;
  height: 42px;
  border-radius: 10px;
  background: var(--surface-subtle);
  border: 1px solid var(--border);
  display: flex;
  align-items: center;
  justify-content: center;
  font-weight: 700;
  font-size: 14px;
  color: var(--ink);
}

@media (max-width: 1040px) {
  .kpi-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
  .board-grid,
  .editor-split {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 820px) {
  .sidebar {
    position: fixed;
    left: -250px;
    z-index: 40;
    transition: left 0.2s ease;
  }
  .sidebar.open {
    left: 0;
  }
  .mobile-menu-btn {
    display: inline-flex;
  }
  .kpi-strip,
  .mode-cards,
  .form-row-3,
  .template-grid {
    grid-template-columns: 1fr;
  }
}
'''

page_tsx = r''''use client';

import { useEffect, useRef, useState } from 'react';
import {
  ArrowUpRight,
  Check,
  Clapperboard,
  Clock,
  Cpu,
  Download,
  Film,
  FolderKanban,
  Grid2X2,
  Layers3,
  Link2,
  Menu,
  Play,
  Plus,
  Scissors,
  Settings2,
  Sparkles,
  Subtitles,
  Upload,
  Video,
  X,
  Zap,
} from 'lucide-react';

type VideoMeta = {
  title: string;
  author: string;
  authorUrl: string;
  thumbnailUrl: string;
  provider: string;
  metadataSource: string;
};

type Clip = {
  id: number;
  title: string;
  start: number;
  end: number;
  score: number;
  reason: string;
};

type Page = 'Dashboard' | 'New project' | 'My clips' | 'Templates' | 'Brand kit' | 'Settings' | 'Editor';

const API_BASE = process.env.NEXT_PUBLIC_CLIPFORGE_API || 'http://127.0.0.1:8000';

const MODES = [
  { id: 'quick', title: 'Auto Highlight', desc: 'Deteksi momen terbaik otomatis', icon: Zap },
  { id: 'manual', title: 'Custom Setup', desc: 'Atur durasi dan jumlah klip', icon: Settings2 },
  { id: 'split', title: 'Split-Cam', desc: 'Tata letak vertikal game & kamera', icon: Grid2X2 },
  { id: 'overlay', title: 'Full Frame', desc: 'Crop penuh ke bingkai vertikal', icon: Layers3 },
];

const TEMPLATES = [
  { name: 'Clean Sans', desc: 'Subtitle putih bersih dengan latar gelap lembut', tag: 'Default' },
  { name: 'Editorial Minimal', desc: 'Tipografi tenang untuk podcast dan wawancara', tag: 'Podcast' },
  { name: 'Bold Caption', desc: 'Kontras tinggi untuk video pendek layar penuh', tag: 'Shorts' },
  { name: 'Subtle Frame', desc: 'Teks ringkas di bagian bawah layar', tag: 'Story' },
];

function youtubeId(raw: string) {
  try {
    const u = new URL(raw);
    if (u.hostname.includes('youtu.be')) return u.pathname.slice(1);
    return u.searchParams.get('v') || u.pathname.match(/\/(?:shorts|embed|live)\/([^/?]+)/)?.[1] || '';
  } catch {
    return '';
  }
}

function clock(sec: number) {
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

function srtTime(sec: number) {
  const ms = Math.max(0, Math.round(sec * 1000));
  const h = Math.floor(ms / 3600000);
  const m = Math.floor((ms % 3600000) / 60000);
  const s = Math.floor((ms % 60000) / 1000);
  const z = ms % 1000;
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')},${String(z).padStart(3, '0')}`;
}

function scanSrt(raw: string): Clip[] {
  const rows = raw.replace(/\r/g, '').split('\n');
  const cues: { t: number; v: string }[] = [];
  for (let i = 0; i < rows.length; i++) {
    const m = rows[i].match(/(\d{1,2}:\d{2}(?::\d{2})?)[,.](\d{3})\s*-->\s*(\d{1,2}:\d{2}(?::\d{2})?)[,.](\d{3})/);
    if (m) {
      const p = m[1].split(':').map(Number);
      const t = p.length === 3 ? p[0] * 3600 + p[1] * 60 + p[2] : p[0] * 60 + p[1];
      const text = (rows[i + 1] || '').trim();
      if (text && !/^\d+$/.test(text)) cues.push({ t, v: text });
    }
  }
  if (!cues.length) throw new Error('Format subtitle belum terbaca. Gunakan SRT/VTT dengan timestamp.');
  const terms = [
    'ternyata', 'akhirnya', 'gila', 'mustahil', 'berhasil', 'gagal', 'menang',
    'kalah', 'rahasia', 'wow', 'serius', 'epic', 'luar biasa', 'tidak mungkin',
    'kaget', 'menangis', 'ketawa', 'marah', 'insane', 'wait', 'what', 'crazy', 'never',
  ];
  const found: Clip[] = [];
  for (let i = 0; i < cues.length; i++) {
    const start = cues[i].t;
    const section = cues.filter((c) => c.t >= start && c.t <= start + 55);
    if (section.length < 3) continue;
    const joined = section.map((c) => c.v).join(' ');
    const lower = joined.toLowerCase();
    const hits = terms.filter((t) => lower.includes(t)).length;
    const ex = (joined.match(/[!?]/g) || []).length;
    const score = Math.min(98, Math.round(53 + hits * 8 + Math.min(8, ex) * 2 + Math.min(10, section.length)));
    if (score < 61 || found.some((x) => Math.abs(x.start - start) < 45)) continue;
    found.push({
      id: found.length + 1,
      title: section[0].v.slice(0, 68),
      start,
      end: start + Math.min(55, Math.max(45, section[section.length - 1].t - start + 4)),
      score,
      reason: `${hits} kata kunci · ${ex} penekanan · ${section.length} baris`,
    });
    if (found.length === 8) break;
  }
  if (!found.length) throw new Error('Belum ditemukan kandidat momen yang kuat.');
  return found.sort((a, b) => b.score - a.score);
}

export default function Home() {
  const [page, setPage] = useState<Page>('New project');
  const [mobile, setMobile] = useState(false);
  const [sourceTab, setSourceTab] = useState<'url' | 'file'>('url');
  const [rightTab, setRightTab] = useState<'clips' | 'transcript'>('clips');
  const [url, setUrl] = useState('');
  const [meta, setMeta] = useState<VideoMeta | null>(null);
  const [mode, setMode] = useState('quick');
  const [duration, setDuration] = useState('45-60');
  const [count, setCount] = useState('5');
  const [language, setLanguage] = useState('Auto detect');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const [transcript, setTranscript] = useState('');
  const [clips, setClips] = useState<Clip[]>([]);
  const [selected, setSelected] = useState(0);
  const [filter, setFilter] = useState('Semua');
  const [preset, setPreset] = useState('Clean Sans');
  const [brand, setBrand] = useState('Creator Studio');
  const [aspect, setAspect] = useState('9:16');
  const [localFile, setLocalFile] = useState<File | null>(null);
  const [fileUrl, setFileUrl] = useState('');
  const [editCaption, setEditCaption] = useState('');
  const [start, setStart] = useState(0);
  const [end, setEnd] = useState(48);
  const [exportState, setExportState] = useState('');
  const [backendStatus, setBackendStatus] = useState<'checking' | 'online' | 'offline'>('checking');
  const picker = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let alive = true;
    fetch(`${API_BASE}/health`)
      .then((r) => {
        if (!r.ok) throw new Error('offline');
        return r.json();
      })
      .then(() => {
        if (alive) setBackendStatus('online');
      })
      .catch(() => {
        if (alive) setBackendStatus('offline');
      });
    return () => {
      alive = false;
    };
  }, []);

  const nav = [
    ['New project', FolderKanban, 'Proyek Baru'],
    ['My clips', Film, 'Daftar Klip'],
    ['Templates', Layers3, 'Gaya Subtitle'],
    ['Brand kit', Sparkles, 'Identitas'],
    ['Settings', Settings2, 'Pengaturan'],
  ] as const;

  async function fetchMeta() {
    setNotice('');
    setMeta(null);
    const trimmed = url.trim();
    if (!/^https?:\/\//i.test(trimmed)) {
      setNotice('Masukkan tautan YouTube yang valid.');
      return;
    }
    setBusy(true);
    try {
      const r = await fetch(`/api/video/metadata?url=${encodeURIComponent(trimmed)}`);
      const data = await r.json();
      if (!r.ok) throw new Error(data.error || 'Metadata tidak dapat diambil.');
      setLocalFile(null);
      if (fileUrl) {
        URL.revokeObjectURL(fileUrl);
        setFileUrl('');
      }
      setMeta(data);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Terjadi kesalahan.');
    } finally {
      setBusy(false);
    }
  }

  async function uploadFile(f?: File) {
    if (!f) return;
    if (!f.type.startsWith('video/')) {
      setNotice('Pilih file video yang valid (MP4, MOV, MKV, WEBM).');
      return;
    }
    setMeta(null);
    setUrl('');
    setLocalFile(f);
    if (fileUrl) URL.revokeObjectURL(fileUrl);
    setFileUrl(URL.createObjectURL(f));
    setBusy(true);
    try {
      const form = new FormData();
      form.append('file', f);
      const r = await fetch(`${API_BASE}/media/metadata`, { method: 'POST', body: form });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || 'Metadata video tidak dapat dibaca.');
      setNotice(`Video siap · ${Math.round(data.duration || 0)} detik · ${data.width || '?'}×${data.height || '?'}`);
    } catch (e) {
      setNotice(`File dimuat untuk preview (${e instanceof Error ? e.message : 'backend offline'}).`);
    } finally {
      setBusy(false);
    }
  }

  async function runAnalysis() {
    const trimmedUrl = url.trim();
    if (!localFile && !trimmedUrl) {
      setNotice('Masukkan tautan YouTube atau pilih file video terlebih dahulu.');
      return;
    }
    setBusy(true);
    setNotice(
      localFile
        ? 'Mentranskripsi audio dan mencari momen terbaik...'
        : 'Mengunduh video YouTube dan menjalankan transkripsi AI...'
    );
    try {
      const [minD, maxD] = duration.split('-').map(Number);
      const form = new FormData();
      if (localFile) {
        form.append('file', localFile);
      } else {
        form.append('url', trimmedUrl);
      }
      form.append(
        'language',
        language === 'Auto detect' ? 'auto' : language === 'Indonesia' ? 'id' : language === 'English' ? 'en' : 'ms'
      );
      form.append('max_clips', count);
      form.append('min_duration', String(minD));
      form.append('max_duration', String(maxD));

      const r = await fetch(`${API_BASE}/analyze`, { method: 'POST', body: form });
      const data = await r.json();
      if (!r.ok) throw new Error(data.detail || 'Analisis gagal.');

      const found: Clip[] = (data.clips || []).map((c: Clip) => ({ ...c }));
      const rows = data.transcript?.segments || [];
      setTranscript(
        rows
          .map(
            (x: { start: number; end: number; text: string }, i: number) =>
              `${i + 1}\n${srtTime(x.start)} --> ${srtTime(x.end)}\n${x.text}`
          )
          .join('\n\n')
      );
      setClips(found);
      setRightTab('clips');
      if (found.length) {
        setSelected(0);
        setStart(found[0].start);
        setEnd(found[0].end);
        setEditCaption(found[0].title);
        setNotice(
          `Selesai: ${found.length} klip ditemukan dari ${rows.length} segmen (${data.transcript?.model?.device || 'local'}).`
        );
      } else {
        setNotice(`Transkripsi selesai (${rows.length} segmen), tetapi belum ada klip dengan skor tinggi.`);
      }
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Terjadi kesalahan saat analisis.');
    } finally {
      setBusy(false);
    }
  }

  function scanManualSrt() {
    try {
      const found = scanSrt(transcript);
      setClips(found);
      setSelected(0);
      setStart(found[0].start);
      setEnd(found[0].end);
      setEditCaption(found[0].title);
      setRightTab('clips');
      setNotice(`${found.length} kandidat klip ditemukan dari transkrip.`);
    } catch (e) {
      setNotice(e instanceof Error ? e.message : 'Transkrip tidak dapat diproses.');
    }
  }

  function openEditor(c: Clip, i: number) {
    setSelected(i);
    setStart(c.start);
    setEnd(c.end);
    setEditCaption(c.title);
    setExportState('');
    setPage('Editor');
  }

  async function doExport() {
    const trimmedUrl = url.trim();
    if (!localFile && !trimmedUrl) {
      setNotice('Masukkan tautan YouTube atau pilih file video terlebih dahulu.');
      return;
    }
    if (end - start < 1) {
      setExportState('Durasi klip minimal 1 detik.');
      return;
    }
    setExportState('Merender MP4 dengan FFmpeg...');
    setBusy(true);
    try {
      const form = new FormData();
      if (localFile) {
        form.append('file', localFile);
      } else {
        form.append('url', trimmedUrl);
      }
      form.append('start', String(start));
      form.append('end', String(end));
      form.append('aspect', aspect);

      const r = await fetch(`${API_BASE}/export`, { method: 'POST', body: form });
      if (!r.ok) {
        let message = 'Export gagal.';
        try {
          const data = await r.json();
          message = data.detail || message;
        } catch {}
        throw new Error(message);
      }
      const blob = await r.blob();
      const href = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = href;
      a.download = `clipforge-${Math.round(start)}s-${Math.round(end)}s.mp4`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(href);
      setExportState('MP4 selesai dibuat dan mulai diunduh.');
    } catch (e) {
      setExportState(e instanceof Error ? e.message : 'Export gagal.');
    } finally {
      setBusy(false);
    }
  }

  const displayedClips =
    filter === 'Skor tertinggi' ? [...clips].sort((a, b) => b.score - a.score) : clips;
  const ytId = youtubeId(url);
  const pageTitle =
    page === 'New project' || page === 'Dashboard'
      ? 'Proyek Baru'
      : page === 'My clips'
      ? 'Daftar Klip'
      : page === 'Templates'
      ? 'Gaya Subtitle'
      : page === 'Brand kit'
      ? 'Identitas Brand'
      : page === 'Settings'
      ? 'Pengaturan'
      : 'Editor Klip';

  return (
    <div className="crm-shell">
      <aside className={`sidebar ${mobile ? 'open' : ''}`}>
        <button className="brand-box" onClick={() => setPage('New project')}>
          <span className="brand-icon">
            <Clapperboard size={16} />
          </span>
          <span className="brand-copy">
            <strong>Clipforge</strong>
            <span>Video Workspace</span>
          </span>
        </button>

        <div className="nav-section-label">MENU UTAMA</div>
        <nav className="nav-stack">
          {nav.map(([key, Icon, label]) => (
            <button
              key={key}
              className={`nav-item ${page === key || (key === 'New project' && page === 'Dashboard') ? 'active' : ''}`}
              onClick={() => {
                setPage(key);
                setMobile(false);
              }}
            >
              <Icon size={16} />
              <span>{label}</span>
              {key === 'My clips' && clips.length > 0 && <span className="nav-count">{clips.length}</span>}
            </button>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="engine-pill">
            <span className={`status-indicator ${backendStatus}`} />
            <span>
              {backendStatus === 'online'
                ? 'Whisper GPU aktif'
                : backendStatus === 'checking'
                ? 'Memeriksa engine...'
                : 'Engine offline'}
            </span>
          </div>
        </div>
      </aside>

      <div className="workspace-area">
        <header className="topbar">
          <div className="topbar-left">
            <button className="mobile-menu-btn" onClick={() => setMobile(!mobile)} aria-label="Menu">
              <Menu size={17} />
            </button>
            <div className="crumb-trail">
              <span>Workspace</span>
              <span>/</span>
              <strong>{pageTitle}</strong>
            </div>
          </div>

          <div className="topbar-right">
            {clips.length > 0 && page !== 'Editor' && (
              <button className="btn-outline" onClick={() => setPage('My clips')}>
                <Film size={14} /> {clips.length} Klip
              </button>
            )}
            <button
              className="btn-dark"
              onClick={() => {
                setPage('New project');
                setNotice('');
              }}
            >
              <Plus size={15} /> Proyek Baru
            </button>
          </div>
        </header>

        <main className="content-wrap">
          <div className="header-row">
            <div>
              <h1>{pageTitle}</h1>
              <p>
                {page === 'Editor'
                  ? 'Sesuaikan rentang waktu, rasio bingkai, dan ekspor berkas MP4.'
                  : page === 'My clips'
                  ? 'Semua potongan momen yang berhasil diekstrak dari video sumber.'
                  : 'Kelola sumber video, atur parameter pemotongan, dan tinjau kandidat klip dalam satu tampilan.'}
              </p>
            </div>
            {page === 'Editor' && (
              <button className="btn-outline" onClick={() => setPage('New project')}>
                Kembali ke proyek
              </button>
            )}
          </div>

          {notice && (
            <div className="alert-card">
              <span>{notice}</span>
              <button onClick={() => setNotice('')} aria-label="Tutup">
                <X size={15} />
              </button>
            </div>
          )}

          {(page === 'New project' || page === 'Dashboard') && (
            <>
              {/* 4 KPI Summary Cards */}
              <div className="kpi-strip">
                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Sumber Video</span>
                    <span className="kpi-icon">
                      <Video size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>{localFile ? 'File Lokal' : meta || ytId ? 'YouTube' : 'Kosong'}</strong>
                    <span className={`pill-tag ${localFile || meta || ytId ? 'green' : ''}`}>
                      {localFile || meta || ytId ? 'Siap' : 'Menunggu'}
                    </span>
                  </div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Klip Terdeteksi</span>
                    <span className="kpi-icon">
                      <Scissors size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>{clips.length} klip</strong>
                    <span className={`pill-tag ${clips.length > 0 ? 'indigo' : ''}`}>
                      Target {count}
                    </span>
                  </div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Durasi & Rasio</span>
                    <span className="kpi-icon">
                      <Clock size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>{duration}s</strong>
                    <span className="pill-tag">{aspect}</span>
                  </div>
                </div>

                <div className="kpi-card">
                  <div className="kpi-top">
                    <span>Engine Transkripsi</span>
                    <span className="kpi-icon">
                      <Cpu size={14} />
                    </span>
                  </div>
                  <div className="kpi-bottom">
                    <strong>Whisper</strong>
                    <span className={`pill-tag ${backendStatus === 'online' ? 'green' : 'amber'}`}>
                      {backendStatus === 'online' ? 'Online' : 'Offline'}
                    </span>
                  </div>
                </div>
              </div>

              <div className="board-grid">
                {/* Left Column */}
                <div className="stack-col">
                  <section className="white-card">
                    <div className="card-head">
                      <div>
                        <h2>Sumber Video</h2>
                        <p>Masukkan tautan YouTube atau unggah berkas lokal.</p>
                      </div>
                      <div className="seg-control">
                        <button
                          className={`seg-btn ${sourceTab === 'url' ? 'active' : ''}`}
                          onClick={() => setSourceTab('url')}
                        >
                          <Link2 size={13} /> YouTube
                        </button>
                        <button
                          className={`seg-btn ${sourceTab === 'file' ? 'active' : ''}`}
                          onClick={() => {
                            setSourceTab('file');
                            picker.current?.click();
                          }}
                        >
                          <Upload size={13} /> Upload File
                        </button>
                      </div>
                    </div>

                    {sourceTab === 'url' ? (
                      <div className="search-input-wrap">
                        <Link2 size={15} color="#9ca3af" />
                        <input
                          value={url}
                          onChange={(e) => setUrl(e.target.value)}
                          onKeyDown={(e) => e.key === 'Enter' && fetchMeta()}
                          placeholder="https://www.youtube.com/watch?v=..."
                        />
                        <button className="btn-dark" onClick={fetchMeta} disabled={busy}>
                          {busy ? 'Memuat...' : 'Muat URL'}
                        </button>
                      </div>
                    ) : (
                      <div className="drop-area">
                        <div>
                          <b style={{ display: 'block', fontSize: 13.5 }}>Pilih berkas video dari perangkat</b>
                          <span style={{ fontSize: 12.5, color: 'var(--ink-muted)' }}>
                            Format MP4, MOV, MKV, atau WEBM
                          </span>
                        </div>
                        <button className="btn-outline" onClick={() => picker.current?.click()}>
                          Pilih File
                        </button>
                      </div>
                    )}

                    <input
                      ref={picker}
                      type="file"
                      accept="video/*"
                      hidden
                      onChange={(e) => uploadFile(e.target.files?.[0])}
                    />

                    {(meta || ytId || fileUrl) && (
                      <div className="preview-box">
                        <div className="preview-frame">
                          {fileUrl ? (
                            <video src={fileUrl} controls />
                          ) : ytId ? (
                            <iframe
                              src={`https://www.youtube.com/embed/${ytId}`}
                              title={meta?.title || 'YouTube preview'}
                              allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                              allowFullScreen
                            />
                          ) : null}
                        </div>
                        <div className="preview-footer">
                          <div style={{ minWidth: 0 }}>
                            <b>{meta?.title || localFile?.name || 'Video YouTube'}</b>
                            <small>
                              {meta
                                ? `${meta.author} · YouTube`
                                : localFile
                                ? `${(localFile.size / 1024 / 1024).toFixed(1)} MB · File lokal`
                                : 'Siap dianalisis'}
                            </small>
                          </div>
                          <button
                            className="btn-ghost-icon"
                            onClick={() => {
                              setMeta(null);
                              setUrl('');
                              setLocalFile(null);
                              if (fileUrl) URL.revokeObjectURL(fileUrl);
                              setFileUrl('');
                            }}
                            aria-label="Hapus sumber"
                          >
                            <X size={15} />
                          </button>
                        </div>
                      </div>
                    )}
                  </section>

                  <section className="white-card">
                    <div className="card-head">
                      <div>
                        <h2>Konfigurasi Pemotongan</h2>
                        <p>Atur metode deteksi dan durasi setiap klip.</p>
                      </div>
                    </div>

                    <div className="mode-cards">
                      {MODES.map((m) => {
                        const Icon = m.icon;
                        return (
                          <button
                            key={m.id}
                            className={`mode-option ${mode === m.id ? 'active' : ''}`}
                            onClick={() => setMode(m.id)}
                          >
                            <span className="mode-badge">
                              <Icon size={14} />
                            </span>
                            <div>
                              <b>{m.title}</b>
                              <small>{m.desc}</small>
                            </div>
                          </button>
                        );
                      })}
                    </div>

                    <div className="form-row-3">
                      <div className="input-field">
                        <label>Durasi target</label>
                        <select value={duration} onChange={(e) => setDuration(e.target.value)}>
                          <option value="30-45">30–45 detik</option>
                          <option value="45-60">45–60 detik</option>
                          <option value="60-90">60–90 detik</option>
                        </select>
                      </div>

                      <div className="input-field">
                        <label>Jumlah klip</label>
                        <select value={count} onChange={(e) => setCount(e.target.value)}>
                          <option value="3">3 klip</option>
                          <option value="5">5 klip</option>
                          <option value="10">10 klip</option>
                          <option value="15">15 klip</option>
                        </select>
                      </div>

                      <div className="input-field">
                        <label>Bahasa audio</label>
                        <select value={language} onChange={(e) => setLanguage(e.target.value)}>
                          <option>Auto detect</option>
                          <option>Indonesia</option>
                          <option>English</option>
                          <option>Malay</option>
                        </select>
                      </div>
                    </div>

                    <button
                      className="btn-dark"
                      style={{ width: '100%', padding: '11px 16px' }}
                      onClick={runAnalysis}
                      disabled={busy}
                    >
                      {busy ? 'Sedang Memproses Video...' : 'Mulai Analisis AI'}
                    </button>
                  </section>
                </div>

                {/* Right Column: Pipeline Klip & Transkrip */}
                <section className="white-card">
                  <div className="card-head">
                    <div>
                      <h2>{rightTab === 'clips' ? 'Pipeline Klip' : 'Transkrip Subtitle'}</h2>
                      <p>
                        {rightTab === 'clips'
                          ? clips.length
                            ? `${clips.length} momen terdeteksi`
                            : 'Daftar potongan otomatis'
                          : 'Format SRT dengan timestamp'}
                      </p>
                    </div>
                    <div className="seg-control">
                      <button
                        className={`seg-btn ${rightTab === 'clips' ? 'active' : ''}`}
                        onClick={() => setRightTab('clips')}
                      >
                        <Scissors size={13} /> Klip {clips.length > 0 ? `(${clips.length})` : ''}
                      </button>
                      <button
                        className={`seg-btn ${rightTab === 'transcript' ? 'active' : ''}`}
                        onClick={() => setRightTab('transcript')}
                      >
                        <Subtitles size={13} /> SRT
                      </button>
                    </div>
                  </div>

                  {rightTab === 'clips' ? (
                    clips.length > 0 ? (
                      <div className="pipeline-list">
                        {clips.map((c, i) => (
                          <div className="pipeline-row" key={c.id}>
                            <span className="duration-chip">
                              {clock(c.start)}–{clock(c.end)}
                            </span>
                            <div className="row-details">
                              <b>{c.title}</b>
                              <small>{c.reason}</small>
                            </div>
                            <span className={`pill-tag ${c.score >= 75 ? 'green' : 'indigo'}`}>
                              {c.score}
                            </span>
                            <button className="btn-outline" onClick={() => openEditor(c, i)}>
                              Edit <ArrowUpRight size={13} />
                            </button>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="empty-panel">
                        <span className="empty-badge">
                          <Film size={18} />
                        </span>
                        <h3>Belum ada kandidat klip</h3>
                        <p>
                          Muat video YouTube atau unggah berkas di sebelah kiri, lalu klik{' '}
                          <strong>Mulai Analisis AI</strong>.
                        </p>
                      </div>
                    )
                  ) : (
                    <div className="stack-col">
                      <textarea
                        className="srt-editor"
                        value={transcript}
                        onChange={(e) => setTranscript(e.target.value)}
                        placeholder={'1\n00:00:04,000 --> 00:00:07,200\nTeks percakapan video...'}
                      />
                      <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                        <button
                          className="btn-dark"
                          onClick={scanManualSrt}
                          disabled={!transcript.trim()}
                        >
                          Pindai Transkrip
                        </button>
                      </div>
                    </div>
                  )}
                </section>
              </div>
            </>
          )}

          {page === 'My clips' && (
            <section className="white-card">
              <div className="card-head">
                <div>
                  <h2>Semua Kandidat Klip</h2>
                  <p>{clips.length} potongan tersimpan pada sesi ini</p>
                </div>
                <select
                  style={{
                    background: 'var(--surface-subtle)',
                    border: '1px solid var(--border)',
                    borderRadius: 10,
                    padding: '7px 12px',
                    fontSize: 13,
                    fontWeight: 500,
                  }}
                  value={filter}
                  onChange={(e) => setFilter(e.target.value)}
                >
                  <option>Semua</option>
                  <option>Skor tertinggi</option>
                </select>
              </div>

              {displayedClips.length ? (
                <div className="pipeline-list">
                  {displayedClips.map((c, i) => (
                    <div className="pipeline-row" key={c.id}>
                      <span className="duration-chip">
                        {clock(c.start)} – {clock(c.end)}
                      </span>
                      <div className="row-details">
                        <b>{c.title}</b>
                        <small>
                          {Math.round(c.end - c.start)} detik · {c.reason}
                        </small>
                      </div>
                      <span className={`pill-tag ${c.score >= 75 ? 'green' : 'indigo'}`}>
                        Skor {c.score}
                      </span>
                      <button className="btn-outline" onClick={() => openEditor(c, i)}>
                        <Scissors size={13} /> Buka Editor
                      </button>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="empty-panel">
                  <span className="empty-badge">
                    <Film size={18} />
                  </span>
                  <h3>Belum ada klip</h3>
                  <p>Buat proyek baru dan jalankan analisis untuk mengisi daftar klip.</p>
                  <div style={{ marginTop: 14 }}>
                    <button className="btn-dark" onClick={() => setPage('New project')}>
                      Buat Proyek
                    </button>
                  </div>
                </div>
              )}
            </section>
          )}

          {page === 'Editor' && (
            <div className="editor-split">
              <div className="editor-canvas">
                <div
                  className={`video-viewport ${
                    aspect === '1:1' ? 'r-1-1' : aspect === '16:9' ? 'r-16-9' : ''
                  }`}
                >
                  {fileUrl ? (
                    <video src={fileUrl} controls />
                  ) : ytId ? (
                    <iframe
                      src={`https://www.youtube.com/embed/${ytId}?start=${Math.floor(start)}`}
                      title="Preview klip"
                      allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
                      allowFullScreen
                    />
                  ) : (
                    <div className="empty-panel" style={{ border: 'none', background: 'transparent', paddingTop: 150, color: '#9ca3af' }}>
                      <Play size={22} />
                      <p style={{ color: '#9ca3af' }}>Belum ada sumber video</p>
                    </div>
                  )}
                  {editCaption.trim() && <div className="live-caption">{editCaption}</div>}
                </div>
              </div>

              <div className="white-card stack-col">
                <div>
                  <h2 style={{ margin: 0, fontSize: 16 }}>Potongan & Ekspor MP4</h2>
                  <p style={{ margin: '2px 0 0', fontSize: 12.5, color: 'var(--ink-muted)' }}>
                    Durasi terpilih: {Math.max(0, Math.round(end - start))} detik
                  </p>
                </div>

                {clips.length > 1 && (
                  <div className="input-field">
                    <label>Pilih kandidat klip</label>
                    <select
                      value={selected}
                      onChange={(e) => {
                        const idx = Number(e.target.value);
                        const c = clips[idx];
                        if (c) openEditor(c, idx);
                      }}
                    >
                      {clips.map((c, idx) => (
                        <option key={c.id} value={idx}>
                          #{idx + 1} · {clock(c.start)}–{clock(c.end)} ({c.title.slice(0, 34)})
                        </option>
                      ))}
                    </select>
                  </div>
                )}

                <div className="trim-inputs">
                  <div className="input-field">
                    <label>Mulai (detik)</label>
                    <input
                      type="number"
                      min={0}
                      step={0.5}
                      value={start}
                      onChange={(e) => setStart(Math.max(0, Number(e.target.value)))}
                    />
                  </div>
                  <div className="input-field">
                    <label>Selesai (detik)</label>
                    <input
                      type="number"
                      min={1}
                      step={0.5}
                      value={end}
                      onChange={(e) => setEnd(Math.max(0, Number(e.target.value)))}
                    />
                  </div>
                </div>

                <div className="input-field">
                  <label>Rasio bingkai</label>
                  <div className="ratio-switch">
                    {(['9:16', '1:1', '16:9'] as const).map((r) => (
                      <button
                        key={r}
                        className={aspect === r ? 'active' : ''}
                        onClick={() => setAspect(r)}
                      >
                        {r}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="input-field">
                  <label>Pratinjau teks layar</label>
                  <input
                    value={editCaption}
                    onChange={(e) => setEditCaption(e.target.value)}
                    placeholder="Tulis catatan atau teks pratinjau..."
                  />
                </div>

                <button className="btn-dark" onClick={doExport} disabled={busy}>
                  <Download size={15} />
                  {busy ? 'Merender MP4...' : 'Export MP4'}
                </button>

                {exportState && (
                  <p style={{ margin: 0, fontSize: 12.5, color: 'var(--ink-secondary)' }}>
                    {exportState}
                  </p>
                )}
              </div>
            </div>
          )}

          {page === 'Templates' && (
            <div className="template-grid">
              {TEMPLATES.map((t) => (
                <button
                  key={t.name}
                  className={`template-box ${preset === t.name ? 'active' : ''}`}
                  onClick={() => setPreset(t.name)}
                >
                  <span className="template-icon">Aa</span>
                  <div style={{ flex: 1 }}>
                    <b style={{ display: 'block', fontSize: 14, color: 'var(--ink)' }}>{t.name}</b>
                    <small style={{ color: 'var(--ink-muted)', fontSize: 12.5 }}>{t.desc}</small>
                  </div>
                  {preset === t.name ? (
                    <Check size={16} color="#111827" />
                  ) : (
                    <span className="pill-tag">{t.tag}</span>
                  )}
                </button>
              ))}
            </div>
          )}

          {page === 'Brand kit' && (
            <section className="white-card stack-col" style={{ maxWidth: 500 }}>
              <div className="input-field">
                <label>Nama studio / brand</label>
                <input value={brand} onChange={(e) => setBrand(e.target.value)} />
              </div>
              <div className="input-field">
                <label>Gaya subtitle bawaan</label>
                <select value={preset} onChange={(e) => setPreset(e.target.value)}>
                  {TEMPLATES.map((t) => (
                    <option key={t.name}>{t.name}</option>
                  ))}
                </select>
              </div>
              <div>
                <button
                  className="btn-dark"
                  onClick={() => setNotice('Pengaturan brand disimpan untuk sesi ini.')}
                >
                  Simpan Perubahan
                </button>
              </div>
            </section>
          )}

          {page === 'Settings' && (
            <section className="white-card stack-col" style={{ maxWidth: 500 }}>
              <div className="input-field">
                <label>Rasio ekspor bawaan</label>
                <select value={aspect} onChange={(e) => setAspect(e.target.value)}>
                  <option value="9:16">9:16 (Vertikal / Shorts / Reels)</option>
                  <option value="1:1">1:1 (Persegi)</option>
                  <option value="16:9">16:9 (Lanskap)</option>
                </select>
              </div>
              <div className="input-field">
                <label>Endpoint backend lokal</label>
                <input value={API_BASE} readOnly />
              </div>
            </section>
          )}
        </main>
      </div>
    </div>
  );
}
'''

(app_dir / "globals.css").write_text(globals_css, encoding="utf-8")
(app_dir / "page.tsx").write_text(page_tsx, encoding="utf-8")
print("UI Clean Light SaaS berhasil diterapkan!")
