---
name: Precision Slate
colors:
  surface: '#f7f9fb'
  surface-dim: '#d8dadc'
  surface-bright: '#f7f9fb'
  surface-container-lowest: '#ffffff'
  surface-container-low: '#f2f4f6'
  surface-container: '#eceef0'
  surface-container-high: '#e6e8ea'
  surface-container-highest: '#e0e3e5'
  on-surface: '#191c1e'
  on-surface-variant: '#424754'
  inverse-surface: '#2d3133'
  inverse-on-surface: '#eff1f3'
  outline: '#727785'
  outline-variant: '#c2c6d6'
  surface-tint: '#005ac2'
  primary: '#0058be'
  on-primary: '#ffffff'
  primary-container: '#2170e4'
  on-primary-container: '#fefcff'
  inverse-primary: '#adc6ff'
  secondary: '#565e74'
  on-secondary: '#ffffff'
  secondary-container: '#dae2fd'
  on-secondary-container: '#5c647a'
  tertiary: '#924700'
  on-tertiary: '#ffffff'
  tertiary-container: '#b75b00'
  on-tertiary-container: '#fffbff'
  error: '#EF4444'
  on-error: '#ffffff'
  error-container: '#ffdad6'
  on-error-container: '#93000a'
  primary-fixed: '#d8e2ff'
  primary-fixed-dim: '#adc6ff'
  on-primary-fixed: '#001a42'
  on-primary-fixed-variant: '#004395'
  secondary-fixed: '#dae2fd'
  secondary-fixed-dim: '#bec6e0'
  on-secondary-fixed: '#131b2e'
  on-secondary-fixed-variant: '#3f465c'
  tertiary-fixed: '#ffdcc6'
  tertiary-fixed-dim: '#ffb786'
  on-tertiary-fixed: '#311400'
  on-tertiary-fixed-variant: '#723600'
  background: '#f7f9fb'
  on-background: '#191c1e'
  surface-variant: '#e0e3e5'
  success: '#10B981'
  warning: '#F59E0B'
  slate-text: '#334155'
  slate-border: '#E2E8F0'
typography:
  headline-lg:
    fontFamily: Inter
    fontSize: 30px
    fontWeight: '700'
    lineHeight: 38px
    letterSpacing: -0.02em
  headline-lg-mobile:
    fontFamily: Inter
    fontSize: 24px
    fontWeight: '700'
    lineHeight: 32px
    letterSpacing: -0.01em
  headline-md:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
  headline-sm:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
  body-lg:
    fontFamily: Inter
    fontSize: 18px
    fontWeight: '400'
    lineHeight: 28px
  body-md:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '400'
    lineHeight: 24px
  body-sm:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  label-md:
    fontFamily: JetBrains Mono
    fontSize: 14px
    fontWeight: '500'
    lineHeight: 20px
    letterSpacing: 0.02em
  label-sm:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.04em
rounded:
  sm: 0.25rem
  DEFAULT: 0.5rem
  md: 0.75rem
  lg: 1rem
  xl: 1.5rem
  full: 9999px
spacing:
  base: 4px
  gutter: 24px
  margin-desktop: 48px
  margin-mobile: 16px
  max-width-content: 1200px
---

## Brand & Style

The brand identity for the design system is centered on technical rigour, transparency, and high-performance utility. It evolves the "Streamlit-plus" aesthetic by moving away from basic prototyping visuals toward a sophisticated **Corporate / Modern** SaaS dashboard experience. The personality is "The Expert Assistant"—quietly powerful, meticulously organized, and fundamentally honest about its data sources.

The visual style leverages **Minimalism** with a heavy focus on data density and clear information hierarchy. It uses a structured grid, generous whitespace to separate logic blocks, and subtle depth to indicate interactive surfaces. The emotional response is one of confidence and reliability; users should feel that the AI's "corrective" nature is an industrial-grade process rather than a black-box mystery. 

Key visual tenets include:
- **Data-First Hierarchy:** Content and evidence are always prioritized over decorative elements.
- **State Transparency:** Clear visual cues for grading (pass/fail/corrected) using a refined semantic palette.
- **High Utility:** Monospaced accents for technical metadata (page numbers, similarity scores) to emphasize precision.

## Colors

The palette is anchored by a deep **Slate** (`#0F172A`) to provide a grounded, authoritative feel, contrasted against a **Vibrant AI Blue** (`#3B82F6`) used strictly for primary actions and "active" AI processing states. 

- **Primary:** AI Blue is the signal of intelligence and action. Use it for primary buttons, active progress indicators, and highlight states.
- **Secondary/Deep Slate:** Used for persistent navigation, sidebar backgrounds, and high-level headers to provide structural weight.
- **Neutrals:** A range of cool grays (`#F8FAFC` to `#E2E8F0`) defines the workspace, keeping the interface feeling crisp and clinical.
- **Semantic States:** Essential for the "Corrective" aspect of the application. 
    - **Success (Green):** Verified context, high similarity, completed indexing.
    - **Warning (Amber):** Triggered query rewrite, low confidence retrieval, rate-limiting warnings.
    - **Error (Red):** Unsupported questions, retrieval failure, document corruption.

## Typography

This design system utilizes **Inter** as the primary workhorse for the interface due to its exceptional legibility at small sizes and its neutral, systematic feel. It conveys the professional "SaaS" tone required for document analysis.

To reinforce the technical nature of the RAG pipeline, **JetBrains Mono** is introduced for labels, metadata, and technical status indicators (e.g., similarity scores, chunk IDs, and model names). 

- **Headlines:** Use tight letter spacing and heavier weights to create a strong sense of structure.
- **Body:** Standardized on 16px for optimal reading of long-form extracted text.
- **Technical Labels:** Small, monospaced caps are used for "System Labels" (e.g., `REWRITTEN QUERY`) to distinguish between AI-generated content and system-generated metadata.

## Layout & Spacing

The layout follows a **Fluid-Fixed Hybrid** model. The sidebar (Knowledge Base/Settings) is fixed-width (280px) to provide a stable anchor, while the main content area (Chat/Pipeline Inspector) fluidly expands to a maximum readable width of 1200px.

- **Grid:** A 12-column grid is used for dashboard views. On desktop, content usually spans 8 columns for the main feed with 4 columns for secondary pipeline details or citations.
- **Rhythm:** An 8px/4px base unit ensures mathematical consistency.
- **Mobile Reflow:** On mobile, the 2-column dashboard collapses into a single-stack view. The sidebar transforms into a bottom-sheet or a hidden drawer to maximize space for the chat interface.
- **Dashboard Density:** High-density layouts are preferred for the "Pipeline Inspector," using 16px padding inside cards to maximize information visibility without feeling cluttered.

## Elevation & Depth

Visual hierarchy is primarily established through **Tonal Layers** rather than heavy shadows. This maintains the clean, data-centric "Streamlit-plus" aesthetic.

- **Level 0 (Background):** Neutral light gray (`#F8FAFC`).
- **Level 1 (Cards/Surface):** Pure White (`#FFFFFF`) with a subtle 1px border in `#E2E8F0`. This is the standard container for document chunks and chat bubbles.
- **Level 2 (Active/Hover):** A very soft, low-opacity ambient shadow (Blur: 8px, Y: 4px, Color: `rgba(15, 23, 42, 0.05)`) used only for interactive elements or modals to indicate they are "lifted" from the data grid.
- **In-set Depth:** Used for the "Input Field" and "Code Blocks" to make them feel like functional, recessed areas of the UI.

## Shapes

The design system uses a **Rounded** shape language (`0.5rem` or `8px`). This strikes a balance between the sharp, rigid look of legacy enterprise software and the overly "bubbly" look of consumer apps.

- **Primary Components:** Buttons, Input Fields, and Cards use the 8px radius.
- **Secondary Tags/Chips:** Use a fully pill-shaped radius to distinguish them as discrete metadata entities.
- **Document Previews:** Use a tighter 4px radius to feel like a "sheet" of paper.

## Components

### Buttons
- **Primary:** Solid `#3B82F6` with white text. 8px radius. High contrast.
- **Secondary:** Transparent background with a Slate border. Used for "Add Document" or "View Source."
- **Ghost:** Minimal padding, slate text, used for "Clear Chat" or "Dismiss."

### Status Indicators (Corrective RAG specific)
- **Grading Badges:** Small chips using semantic colors. A "Relevant" chunk gets a subtle green tint background with dark green text.
- **Rewriting Banner:** A full-width amber banner that appears briefly above the chat when the system decides to rewrite the query.

### Input Fields
- **Search/Query Bar:** Large, centered, with a distinct "focus" state (2px blue border). 
- **Upload Zone:** A dashed-border container (`#E2E8F0`) that turns primary blue on drag-over.

### Cards & Citations
- **Source Cards:** Found in the sidebar or below answers. They feature a monospaced label for the file type (e.g., `PDF`) and a bold title.
- **Chunk Blocks:** Distinguished by a light gray left-border to indicate "quoted" or "extracted" content.

### Lists
- **Document List:** A clean, multi-column list showing Filename, Size, and Status (Indexed/Error) with an inline "Delete" action on hover.