# Phase 1 Component Architecture & UI Wireframes
## Comprehensive UI/UX Design for Specialized Component Systems

**Document Version:** 1.0  
**Date:** March 2026  
**Status:** DRAFT - For Review  
**Scope:** UI component design, wireframes, and navigation flows for Phase 1

---

## Table of Contents

1. [Design System Overview](#design-system-overview)
2. [Color Palette & Typography](#color-palette--typography)
3. [Component Library (50+ Components)](#component-library-50-components)
4. [Page Layouts & Navigation](#page-layouts--navigation)
5. [Dionysus (Librarian) UI](#dionysus-librarian-ui)
6. [Odin (All-Father) UI](#odin-all-father-ui)
7. [Merlin (Personal Assistant) UI](#merlin-personal-assistant-ui)
8. [Responsive Design](#responsive-design)
9. [Accessibility (WCAG 2.1 AA)](#accessibility-wcag-21-aa)
10. [Animation & Transitions](#animation--transitions)

---

## Design System Overview

### Design Principles

1. **Clarity** - Information hierarchy clear, no ambiguity
2. **Consistency** - Patterns repeated across all 3 UIs
3. **Delight** - Smooth animations, satisfying interactions
4. **Efficiency** - Users accomplish tasks quickly
5. **Accessibility** - Usable by everyone, all abilities
6. **Responsiveness** - Works on mobile, tablet, desktop

### Frameworks & Libraries

- **UI Framework:** React 18+ with TypeScript
- **Styling:** Tailwind CSS 3.3+ with custom configuration
- **Icons:** React Icons (24+ icon sets, 3000+ icons)
- **Charts:** Recharts for data visualization
- **Animation:** Framer Motion for smooth transitions
- **State Management:** Redux Toolkit with hooks
- **Component Documentation:** Storybook 7+

### Responsive Breakpoints

```css
xs: 320px   /* Mobile */
sm: 640px   /* Tablet portrait */
md: 768px   /* Tablet landscape */
lg: 1024px  /* Desktop */
xl: 1280px  /* Large desktop */
2xl: 1536px /* Extra large */
```

---

## Color Palette & Typography

### Primary Colors (Per-Module)

```
Dionysus (Knowledge):
  Primary: #3B82F6 (Blue)
  Dark: #1E40AF
  Light: #93C5FD
  Accent: #EFF6FF

Odin (Orchestration):
  Primary: #8B5CF6 (Purple)
  Dark: #5B21B6
  Light: #DDD6FE
  Accent: #F5F3FF

Merlin (Personal):
  Primary: #EC4899 (Pink)
  Dark: #831843
  Light: #FBCFE8
  Accent: #FDF2F8

System Colors:
  Success: #10B981 (Green)
  Warning: #F59E0B (Amber)
  Error: #EF4444 (Red)
  Info: #06B6D4 (Cyan)
  Gray: #6B7280
```

### Typography Scale

```
Font Family: Inter (sans-serif)

Sizes:
  xs: 12px (help text, labels)
  sm: 14px (captions)
  base: 16px (body, standard)
  lg: 18px (lead text)
  xl: 20px (subheadings)
  2xl: 24px (section headings)
  3xl: 30px (page titles)
  4xl: 36px (hero text)

Line Heights:
  tight: 1.25 (headlines)
  normal: 1.5 (body text)
  relaxed: 1.75 (readable prose)
  loose: 2 (definitions)

Font Weights:
  light: 300
  normal: 400
  medium: 500
  semibold: 600
  bold: 700
  extrabold: 800
```

---

## Component Library (50+ Components)

### Layout Components (8)

```
01. Container
    Props: size (sm|md|lg|xl), padding, maxWidth
    Usage: Wrap page content
    
02. Grid
    Props: cols (1-12), gap, responsive
    Usage: Multi-column layouts
    
03. Flex
    Props: direction, justify, align, gap, wrap
    Usage: Flexible layouts
    
04. Stack
    Props: direction, spacing, divider
    Usage: Vertical/horizontal stacks
    
05. Card
    Props: bordered, shadow, elevation, hover
    Usage: Content containers
    
06. Sidebar
    Props: collapsible, width, sticky
    Usage: Navigation sidebars
    
07. Header
    Props: sticky, shadow, variant (light|dark)
    Usage: Page headers
    
08. Footer
    Props: variant, columns, socialLinks
    Usage: Page footers
```

### Form Components (12)

```
01. Input
    Props: type, placeholder, value, onChange, error, disabled
    Variants: text, email, password, url, number, search
    States: default, focus, disabled, error, loading
    
02. Textarea
    Props: rows, minHeight, maxHeight, resizable
    Features: Auto-expand, character count, placeholder
    
03. Select
    Props: options, value, onChange, multiple, searchable
    Features: Type-ahead search, custom rendering, grouping
    
04. Checkbox
    Props: checked, onChange, disabled, indeterminate
    Variants: square, rounded
    
05. Radio
    Props: value, checked, onChange, name, disabled
    Variants: standard, card-based
    
06. Toggle
    Props: checked, onChange, disabled, size
    States: on, off, transitioning
    
07. DatePicker
    Props: value, onChange, range, disabled, timezone
    Features: Calendar, time, preset ranges
    
08. TimePicker
    Props: value, onChange, format (12h|24h), step
    Features: Dropdown or input-based
    
09. ColorPicker
    Props: value, onChange, allowAlpha, presets
    Modes: Hex, RGB, HSL, palette
    
10. FileUpload
    Props: accept, multiple, maxSize, onUpload
    Features: Drag & drop, progress, preview
    
11. FormField
    Props: label, error, required, hint, disabled
    Usage: Wrapper for input + label + error
    
12. FormGroup
    Props: title, description, children
    Usage: Group related fields
```

### Button Components (8)

```
01. Button
    Props: variant, size, disabled, loading, icon
    Variants: primary, secondary, outline, ghost, danger
    Sizes: xs, sm, md, lg, xl
    States: default, hover, active, disabled, loading
    
02. IconButton
    Props: icon, variant, size, label (accessibility)
    Usage: Compact icon-only buttons
    
03. ButtonGroup
    Props: children, separated, fullWidth
    Usage: Group related buttons
    
04. DropdownButton
    Props: label, items, onSelect, variant
    Usage: Button with dropdown menu
    
05. SplitButton
    Props: label, items, onAction, onDropdown
    Usage: Button + dropdown menu
    
06. ToggleButton
    Props: pressed, onChange, label, icon
    Usage: Toggle-state buttons
    
07. LinkButton
    Props: href, external, icon, underline
    Usage: Button styled as link
    
08. FloatingActionButton (FAB)
    Props: icon, onClick, extended (label), color
    Usage: Primary action button (bottom-right)
```

### Data Display Components (12)

```
01. Table
    Props: columns, data, sortable, filterable, selectable
    Features: Sorting, filtering, selection, pagination
    Virtualization: For 1000+ rows
    Responsive: Stacked on mobile
    
02. DataGrid
    Props: columns, rows, pagination, sort, filter
    Features: Advanced filtering, resizable columns, frozen columns
    Performance: Virtual scrolling, cell virtualization
    
03. List
    Props: items, renderItem, selectable, virtualized
    Features: Item selection, keyboard navigation
    
04. Tree
    Props: items, expandable, selectable, filterable
    Features: Hierarchy display, expand/collapse
    
05. Timeline
    Props: items, variant (vertical|horizontal), responsive
    Usage: Sequential events, process flows
    
06. Tabs
    Props: tabs, activeTab, onChange, variant
    Variants: bordered, underline, pills, vertical
    
07. Accordion
    Props: items, allowMultiple, activeIndex
    Features: Collapsible sections, icons
    
08. Breadcrumb
    Props: items, maxItems, separator, responsive
    Usage: Navigation hierarchy
    
09. Badge
    Props: count, variant, color, dot, icon
    Variants: standard, outline, filled, gradient
    
10. Avatar
    Props: src, name, size, fallback, status
    Features: Image, initials, icons, status indicator
    
11. Chip
    Props: label, icon, onDelete, color, variant
    Usage: Tags, selections, filters
    
12. Progress
    Props: value, max, variant, label, showLabel
    Variants: bar, circle, steps, linear
```

### Feedback Components (8)

```
01. Alert
    Props: variant, title, description, icon, closable
    Variants: info, success, warning, error
    
02. Toast/Notification
    Props: type, message, duration, action
    Features: Stack notifications, auto-dismiss, actions
    Position: top-right, bottom-right, center, etc.
    
03. Tooltip
    Props: content, side, delay, disabled, color
    Triggers: hover, focus, click
    Animation: Fade-in/out
    
04. Popover
    Props: content, trigger, side, closeOnEscape
    Usage: Rich content tooltips
    
05. Modal/Dialog
    Props: isOpen, onClose, title, footer, size
    Variants: dialog, alert, confirmation
    
06. Drawer
    Props: isOpen, onClose, position, size
    Position: left, right, top, bottom
    
07. Skeleton
    Props: count, type (text|avatar|card|table)
    Usage: Content loading placeholder
    
08. Spinner
    Props: size, color, text
    Variants: circle, dots, bar, pulse
```

### Input Enhancement Components (6)

```
01. SearchInput
    Props: value, onChange, onSubmit, placeholder, suggestions
    Features: Type-ahead, suggestions, recent searches
    
02. TagInput
    Props: tags, onChange, onAdd, onRemove, suggestions
    Usage: Multi-value input (emails, tags, keywords)
    
03. RatingInput
    Props: value, onChange, max, precision, readOnly
    Display: Stars, hearts, or custom icons
    
04. RichTextEditor
    Props: value, onChange, toolbar, formats, height
    Features: WYSIWYG, markdown support, formatting
    
05. CodeEditor
    Props: value, onChange, language, height, readOnly, theme
    Features: Syntax highlighting, line numbers
    
06. Markdown Previewer
    Props: content, variant (side-by-side|tabbed)
    Features: Live preview, syntax highlighting
```

### Navigation Components (6)

```
01. Navigation Bar
    Props: logo, links, actions, user menu, sticky
    Features: Logo, nav links, action buttons, user dropdown
    
02. Sidebar Navigation
    Props: items, collapsible, sticky, width
    Features: Nested items, icons, badges, collapse
    
03. Tab Navigation
    Props: tabs, activeTab, onChange, scrollable
    Variants: underline, bordered, pills
    
04. Pagination
    Props: current, total, pageSize, onChange
    Features: Page numbers, prev/next, jump to page
    
05. Stepper
    Props: steps, activeStep, onChange, variant
    Variant: vertical, horizontal
    
06. Breadcrumb Navigation
    Props: items, separator, maxItems
    Features: Responsive, clickable items
```

---

## Page Layouts & Navigation

### Global Navigation Structure

```
┌─────────────────────────────────────────────────────────────┐
│ [Logo] Navigation Bar [Search] [Notifications] [User Menu]  │
├──────────────┬──────────────────────────────────────────────┤
│              │                                              │
│  Sidebar     │           Main Content Area                 │
│  ────────    │  ┌────────────────────────────────────────┐ │
│  • Dashboard │  │ Page Title                             │ │
│  • Dionysus  │  │ ────────────────────────────────────── │ │
│  • Odin      │  │ [Tabs/Filters/Actions]                 │ │
│  • Merlin    │  │ ────────────────────────────────────── │ │
│  • Settings  │  │                                        │ │
│              │  │ Content (Cards, Tables, Lists, etc.)  │ │
│  ────────    │  │                                        │ │
│  • Help      │  │                                        │ │
│  • Feedback  │  │                                        │ │
│  • Logout    │  └────────────────────────────────────────┘ │
│              │                                              │
└──────────────┴──────────────────────────────────────────────┘
```

### Desktop Layout (1024px+)

```
Sidebar Width: 260px
Content Area: Remaining width - padding
Navigation: Vertical sidebar + top bar
Spacing: 16px (standard gutter)
```

### Tablet Layout (768px - 1023px)

```
Sidebar: Collapsible (hamburger menu)
Width: Full content area
Navigation: Top bar + optional sidebar drawer
Spacing: 12px (reduced gutter)
```

### Mobile Layout (320px - 767px)

```
Sidebar: Hidden, drawer on demand
Content: Full width
Navigation: Bottom navigation (5 tabs) or top bar
Spacing: 8px (minimal gutter)
```

---

## Dionysus (Librarian) UI

### Module Overview

**Purpose:** Document/knowledge management  
**Primary Colors:** Blue (#3B82F6)  
**Icons:** Book, Folder, Search, Tag, Share

### Page 1: Document List View

```
┌─ Dionysus ───────────────────────────────────────────────────┐
│                                                              │
│ [Filter] [Sort ▼] [View ▼]              [+ New Document]  │
│ ──────────────────────────────────────────────────────────  │
│                                                              │
│ [Blue card]                [Blue card]                      │
│ Advanced TypeScript        Design Patterns                  │
│ 2,500 words · 8 min read   1,800 words · 5 min read        │
│ Last updated: 3 days ago   Last updated: 1 week ago        │
│                                                              │
│ [Blue card]                [Blue card]                      │
│ React Hooks Guide          State Management                 │
│ 3,200 words · 10 min read  2,100 words · 7 min read        │
│                                                              │
│ [Previous] [1] [2] [3] [Next]                              │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- SearchInput (filter by title/tags)
- Select (sort options)
- Select (view type: cards/list/grid)
- Card (document card with metadata)
- Pagination

### Page 2: Document Editor View

```
┌─ Document: Advanced TypeScript ──────────────────────────────┐
│ [◄ Back] [Save] [Publish] [Delete] [More ▼]               │
├──────────────────────────────────────────────────────────────┤
│ Title: [Advanced TypeScript Patterns...............]          │
│ Collection: [TypeScript Knowledge ▼]                         │
│                                                              │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ [B][I][U][Link][List][Quote]|[Insert] [Markdown ▼]      │ │
│ ├──────────────────────────────────────────────────────────┤ │
│ │                                                          │ │
│ │ # Advanced TypeScript Patterns                          │ │
│ │                                                          │ │
│ │ TypeScript is a powerful language that extends...      │ │
│ │                                                          │ │
│ │ ## 1. Utility Types                                    │ │
│ │                                                          │ │
│ │ Utility types allow you to create new types...         │ │
│ │                                                          │ │
│ │ ```typescript                                            │ │
│ │ type Readonly<T> = {                                    │ │
│ │   readonly [P in keyof T]: T[P];                        │ │
│ │ }                                                        │ │
│ │ ```                                                      │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                              │
│ Tags: [typescript] [design-patterns] [+Add]                 │
│ Sharing: Private • [Share ▼]                                │
│ Last saved: 2 minutes ago                                   │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- RichTextEditor (main content)
- Input (title)
- Select (collection)
- Button (save, publish, delete)
- TagInput (tags)
- Textarea (description)

### Page 3: Collection Browser

```
┌─ Collections ─────────────────────────────────────────────────┐
│                                                              │
│ [+ New Collection] [Sort ▼]                                 │
│                                                              │
│ ┌──────────────────────┐ ┌──────────────────────┐          │
│ │ [📚] TypeScript      │ │ [📚] React Patterns  │          │
│ │ Knowledge Base       │ │ Advanced Techniques  │          │
│ │ 15 documents         │ │ 8 documents          │          │
│ │ Updated: 3 days ago  │ │ Updated: 1 week ago  │          │
│ │ [Open] [Edit] [...]  │ │ [Open] [Edit] [...]  │          │
│ └──────────────────────┘ └──────────────────────┘          │
│                                                              │
│ ┌──────────────────────┐ ┌──────────────────────┐          │
│ │ [📚] Frontend Dev    │ │ [📚] Backend Guide   │          │
│ │ Frontend Development │ │ Backend Patterns     │          │
│ │ 12 documents         │ │ 10 documents         │          │
│ │ Updated: 5 days ago  │ │ Updated: 2 weeks ago │          │
│ │ [Open] [Edit] [...]  │ │ [Open] [Edit] [...]  │          │
│ └──────────────────────┘ └──────────────────────┘          │
│                                                              │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Card (collection card)
- Button (actions)
- Grid (responsive layout)

### Page 4: Search Results

```
┌─ Search: "typescript" ────────────────────────────────────────┐
│                                                              │
│ [Search input with filters] [Advanced Search]               │
│ ──────────────────────────────────────────────────────────  │
│ Filters: [Language: All ▼] [Updated: All ▼]                │
│                                                              │
│ Advanced TypeScript Patterns                                │
│ Document · TypeScript Knowledge · Updated 3 days ago       │
│ A guide to advanced TypeScript design patterns...         │
│ #typescript #design-patterns                               │
│ [View] [More Info]                                          │
│ ──────────────────────────────────────────────────────────  │
│                                                              │
│ Design Patterns in TypeScript                               │
│ Document · Frontend Dev · Updated 1 week ago               │
│ Common design patterns implemented in TypeScript...       │
│ #patterns #oop                                              │
│ [View] [More Info]                                          │
│ ──────────────────────────────────────────────────────────  │
│                                                              │
│ TypeScript Tips & Tricks                                    │
│ Document · React Patterns · Updated 2 weeks ago            │
│ Lesser-known TypeScript features and best practices...   │
│ #typescript #tips                                           │
│ [View] [More Info]                                          │
│                                                              │
│ [Previous] [1] [2] [3] [4] [Next]                          │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- SearchInput (main search)
- Select (filters)
- List (search results)
- Pagination

---

## Odin (All-Father) UI

### Module Overview

**Purpose:** Workflow orchestration & automation  
**Primary Colors:** Purple (#8B5CF6)  
**Icons:** Zap, Workflow, Target, Clock, Play

### Page 1: Workflow Dashboard

```
┌─ Odin ─────────────────────────────────────────────────────┐
│                                                            │
│ [Filter] [Sort ▼]                    [+ New Workflow]   │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ ┌─────────────────────────────┐ ┌──────────────────────┐ │
│ │ Daily Standup               │ │ Weekly Report        │ │
│ │ [▶] Active                  │ │ [⏸] Paused           │ │
│ │ Runs: 23 · Success: 21      │ │ Runs: 4 · Success: 4 │ │
│ │ Last run: 2 hours ago ✓     │ │ Last run: 3 days ago │ │
│ │ Next: Today at 9:00 AM      │ │ Next: Friday 10:00   │ │
│ │ [Edit] [Run Now] [...]      │ │ [Edit] [Run Now] [...] │
│ └─────────────────────────────┘ └──────────────────────┘ │
│                                                            │
│ ┌─────────────────────────────┐ ┌──────────────────────┐ │
│ │ Deployment Pipeline         │ │ Backup Task          │ │
│ │ [▶] Active                  │ │ [⏸] Paused           │ │
│ │ Runs: 156 · Success: 154    │ │ Runs: 52 · Success: 50│
│ │ Last run: 1 day ago ✓       │ │ Last run: 1 day ago ✓ │
│ │ Next: On-demand             │ │ Next: Tomorrow 2:00 AM│
│ │ [Edit] [Run Now] [...]      │ │ [Edit] [Run Now] [...] │
│ └─────────────────────────────┘ └──────────────────────┘ │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Card (workflow card)
- Button (actions)
- Badge (status)
- Grid (responsive)

### Page 2: Workflow Builder

```
┌─ Create Workflow: Daily Standup ──────────────────────────┐
│ [◄ Back] [Save] [Preview] [Run Test]                    │
├──────────────────────────────────────────────────────────┤
│                                                          │
│ Workflow Details:                                        │
│ Name: [Daily Standup...........................]          │
│ Description: [Collect daily standup updates......]      │
│ Timezone: [UTC ▼]                                       │
│                                                          │
│ ┌─ Steps ─────────────────────────────────────────────┐ │
│ │ [+ Add Step]                                        │ │
│ │                                                      │ │
│ │ 1. Send Email (Email)                             │ │
│ │    Recipients: [team@example.com]                  │ │
│ │    Subject: [Daily Standup............]            │ │
│ │    Template: [standup ▼]                           │ │
│ │    [Edit] [Delete]                                │ │
│ │                                                      │ │
│ │    ↓                                               │ │
│ │                                                      │ │
│ │ 2. Wait (Delay)                                   │ │
│ │    Duration: [1] [hour ▼]                         │ │
│ │    [Edit] [Delete]                                │ │
│ │                                                      │ │
│ │    ↓                                               │ │
│ │                                                      │ │
│ │ 3. Send Notification (Notify)                    │ │
│ │    Channels: [Slack ✓] [Email ✓]                 │ │
│ │    Message: [Updated status..........]            │ │
│ │    [Edit] [Delete]                                │ │
│ │                                                      │ │
│ └────────────────────────────────────────────────────┘ │
│                                                          │
│ Trigger:                                                │
│ [Schedule ▼] Every [Monday-Friday] at [09:00] [AM/PM]  │
│ OR [Webhook] OR [Manual]                                │
│                                                          │
└──────────────────────────────────────────────────────────┘
```

**Components Used:**
- Input (workflow details)
- Textarea (description)
- List (steps, draggable)
- Button (step actions)
- Select (step types, triggers)
- Modal (step configuration)

### Page 3: Execution Monitoring

```
┌─ Execution: Daily Standup (March 26, 2026 9:00 AM) ────────┐
│                                                            │
│ Status: [In Progress] Progress: [████████░░░░░░░░░] 60%   │
│                                                            │
│ Timeline:                                                  │
│                                                            │
│ ✓ 09:00:00 - Step 1: Send Email (Completed in 2s)       │
│   Sent to 5 recipients                                    │
│   [Details ▼]                                              │
│                                                            │
│ ✓ 09:00:02 - Step 2: Wait (In Progress)                 │
│   Elapsed: 58 minutes · Remaining: 2 minutes              │
│   [Details ▼]                                              │
│                                                            │
│ ⊙ 09:03:00 - Step 3: Send Notification (Pending)        │
│   Will execute when step 2 completes                      │
│   [Details ▼]                                              │
│                                                            │
│ Logs:                                                      │
│ ┌─────────────────────────────────────────────────────┐  │
│ │ [INFO] Execution started                            │  │
│ │ [INFO] Executing step 1: Send Email                │  │
│ │ [INFO] Email sent to: john@example.com             │  │
│ │ [INFO] Email sent to: jane@example.com             │  │
│ │ [DEBUG] Response time: 1245ms                       │  │
│ │ [INFO] Step 1 completed successfully                │  │
│ │ [INFO] Executing step 2: Wait                       │  │
│ └─────────────────────────────────────────────────────┘  │
│                                                            │
│ [Pause] [Resume] [Cancel] [Restart]                       │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Progress (overall progress bar)
- Timeline (step visualization)
- Accordion (expandable steps)
- CodeBlock (logs)
- Button (controls)

### Page 4: Task Management

```
┌─ Tasks ────────────────────────────────────────────────────┐
│                                                            │
│ [Filter ▼] [Sort ▼] [View ▼]        [+ New Task]        │
│ Filters: [Status: All] [Priority: All] [Due: All]        │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ [HIGH PRIORITY]                                           │
│ ✓ Review API documentation                               │
│   Due: Today · Assigned to: You                          │
│   From: Deployment Pipeline (Mar 26, 9:00 AM)          │
│   [View] [Complete] [Edit]                               │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ [NORMAL PRIORITY]                                        │
│ □ Update README file                                      │
│   Due: Tomorrow · Assigned to: You                       │
│   From: Weekly Report (Mar 26, 10:00 AM)               │
│   [View] [Complete] [Edit]                               │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ □ Test new features                                       │
│   Due: Mar 28 · Assigned to: Team                        │
│   From: Deployment Pipeline (Mar 26, 9:00 AM)          │
│   [View] [Complete] [Edit]                               │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ [Previous] [1] [2] [Next]                                 │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Select (filters)
- Table/List (task items)
- Badge (status, priority)
- Button (actions)
- Pagination

---

## Merlin (Personal Assistant) UI

### Module Overview

**Purpose:** Personal life management & context  
**Primary Colors:** Pink (#EC4899)  
**Icons:** Heart, Target, Sparkles, Book, Settings

### Page 1: Personal Dashboard

```
┌─ Merlin ──────────────────────────────────────────────────┐
│                                                           │
│ Welcome back, John! 👋                                   │
│ Today is March 26, 2026 · 9:00 AM PST                   │
│                                                           │
│ ┌──────────────────┐ ┌──────────────────┐               │
│ │ 📚 Today's Goals │ │ 💪 This Week     │               │
│ │ 3 of 5 Complete  │ │ 18 of 25 Complete│               │
│ │ ████████░░ 60%   │ │ ████████░░ 72%   │               │
│ │ [View All]       │ │ [View All]       │               │
│ └──────────────────┘ └──────────────────┘               │
│                                                           │
│ ┌──────────────────┐ ┌──────────────────┐               │
│ │ 📅 Upcoming      │ │ 🔥 Active Tasks  │               │
│ │ 5 events this week│ │ 12 items         │               │
│ │                  │ │                  │               │
│ │ [View Calendar]  │ │ [View Tasks]     │               │
│ └──────────────────┘ └──────────────────┘               │
│                                                           │
│ Recent Insights:                                         │
│ ┌────────────────────────────────────────────────────┐  │
│ │ • You've completed 8 tasks this week (↑ 20%)      │  │
│ │ • Learning goal at 75% (keep going!)              │  │
│ │ • Next workflow: Daily Standup @ 9:00 AM          │  │
│ │ • Recommended: Start "Advanced TypeScript" doc    │  │
│ └────────────────────────────────────────────────────┘  │
│                                                           │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Card (metric cards)
- Progress (goal progress)
- List (insights)
- Grid (responsive layout)

### Page 2: Goal Tracker

```
┌─ Goals ────────────────────────────────────────────────────┐
│                                                            │
│ [+ New Goal] [Filter ▼] [Sort ▼]                         │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ 📚 Learning: Advanced TypeScript                          │
│ Status: In Progress · Target: 2026-04-30                │
│ Progress: █████████░░░░░░░░░░ 45% (9 of 20 units)      │
│ Daily Goal: Complete 2 lessons                           │
│   ✓ Lesson 1: Utility Types                             │
│   ✓ Lesson 2: Advanced Generics                         │
│   □ Lesson 3: Conditional Types (Today)                 │
│ [Edit Goal] [Complete Early] [Delete]                   │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ 💪 Fitness: 30-Day Challenge                             │
│ Status: In Progress · Target: 2026-04-25                │
│ Progress: ████████████░░░░░░░░░░░░░░░░░░░░░ 35/30     │
│ Daily Goal: 30 minutes of exercise                       │
│   ✓ Yesterday: 35 minutes                               │
│   ✓ Today: 30 minutes                                   │
│   □ Tomorrow: 30 minutes (planned)                       │
│ Weekly Chart: [Chart showing daily progress]             │
│ [Edit Goal] [Complete Early] [Delete]                   │
│ ─────────────────────────────────────────────────────── │
│                                                            │
│ 📖 Reading: Finish 2 Books                               │
│ Status: Active · Target: 2026-06-30                     │
│ Progress: ██░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░ 5%   │
│ Currently Reading: "Clean Code" (Ch. 3 of 12)            │
│ Page: 45 of 300 (15%)                                    │
│ [Update Progress] [Edit Goal] [Delete]                  │
│                                                            │
│ ✓ Completed: Learn React Hooks                          │
│ Completed: 2026-02-28 · 40 hours invested               │
│ [Review] [Archive]                                       │
│                                                            │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Card (goal card)
- Progress (goal progress)
- List (subtasks)
- Chart (progress visualization)
- Button (goal actions)
- Input (update progress)

### Page 3: Personal Context

```
┌─ Personal Context ────────────────────────────────────────┐
│                                                           │
│ Profile Information:                                      │
│ [Avatar]                                                  │
│ Name: John Doe                                            │
│ Email: john@example.com                                   │
│ Status: Available · Last seen: Now                       │
│                                                           │
│ Quick Stats:                                              │
│ ┌──────────┬──────────┬──────────┬──────────┐            │
│ │ 24 Docs  │ 12 Goals │ 31 Tasks │ 5 Flows  │            │
│ │ Created  │ Active   │ Open     │ Running  │            │
│ └──────────┴──────────┴──────────┴──────────┘            │
│                                                           │
│ Preferences:                                              │
│ ┌────────────────────────────────────────────────────┐  │
│ │ Theme: [Light ●] [Dark]                           │  │
│ │ Notifications: [Email ✓] [Slack ✓] [SMS ✗]       │  │
│ │ Timezone: [America/New_York ▼]                    │  │
│ │ Language: [English ▼]                             │  │
│ │ Daily Digest: [Enabled ✓] Time: [09:00 AM ▼]     │  │
│ │ Weekly Review: [Enabled ✓] Day: [Friday ▼]       │  │
│ └────────────────────────────────────────────────────┘  │
│                                                           │
│ Connected Services:                                       │
│ [Gmail ✓] [Slack ✓] [Calendar ✓] [GitHub ✗] [+Add]   │
│                                                           │
│ Privacy & Security:                                       │
│ [Change Password] [Session History] [Data Export]        │
│                                                           │
└────────────────────────────────────────────────────────────┘
```

**Components Used:**
- Avatar (user profile)
- Input (profile info)
- Toggle (preferences)
- Select (settings)
- Button (connected services)
- List (sessions/security)

---

## Responsive Design

### Mobile-First Approach

**Base**: Design for 320px first  
**Expand**: Add complexity for larger screens  

### Breakpoints Implementation

```typescript
// Tailwind configuration
module.exports = {
  theme: {
    screens: {
      'xs': '320px',   // Mobile
      'sm': '640px',   // Tablet portrait
      'md': '768px',   // Tablet landscape
      'lg': '1024px',  // Desktop
      'xl': '1280px',  // Large desktop
      '2xl': '1536px'  // Extra large
    }
  }
}

// Usage in components
<div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
  {/* Responsive grid: 1 col mobile, 2 tablet, 3 desktop */}
</div>
```

### Component Responsive Behavior

**Cards:**
- Mobile: Full width, stacked
- Tablet: 2 per row
- Desktop: 3-4 per row

**Tables:**
- Mobile: Vertical list format
- Tablet: Horizontal scroll
- Desktop: Full width

**Sidebar:**
- Mobile: Hidden, drawer on request
- Tablet: Collapsible with icon
- Desktop: Always visible

**Navigation:**
- Mobile: Bottom tab bar
- Tablet: Top bar + collapsible sidebar
- Desktop: Persistent sidebar

---

## Accessibility (WCAG 2.1 AA)

### Keyboard Navigation

```
Tab: Move focus to next element
Shift+Tab: Move focus to previous
Enter: Activate button
Space: Toggle checkbox/radio
Arrow Keys: Navigate list/menu items
Escape: Close modal/dropdown
```

### Screen Reader Support

```typescript
// Button with accessible label
<button 
  aria-label="Create new document"
  className="icon-button"
>
  <PlusIcon />
</button>

// Form field with associated label
<label htmlFor="email">Email Address</label>
<input id="email" type="email" />

// Accessible list
<ul role="list">
  <li role="listitem">Item 1</li>
  <li role="listitem">Item 2</li>
</ul>

// Loading spinner
<div 
  role="status" 
  aria-live="polite"
  aria-label="Loading content..."
>
  <Spinner />
</div>
```

### Color Contrast

- **AA Standard:** 4.5:1 for text, 3:1 for UI components
- **AAA Standard:** 7:1 for text, 4.5:1 for UI components
- All colors tested with WebAIM contrast checker

### Focus Management

- Visible focus indicators (blue outline)
- Focus order follows logical flow
- Modal focus trapped during open
- Focus returned after modal close

### Alt Text & Descriptions

```tsx
<img src="document.png" alt="Document icon" />

<Chart
  aria-label="Sales chart showing quarterly revenue"
  description="Q1: $100K, Q2: $150K, Q3: $175K, Q4: $200K"
/>
```

---

## Animation & Transitions

### Transition Library

**Tool:** Framer Motion 10+

```typescript
// Button hover animation
<motion.button
  whileHover={{ scale: 1.05 }}
  whileTap={{ scale: 0.95 }}
  transition={{ duration: 0.2 }}
>
  Click me
</motion.button>

// Page transition
<motion.div
  initial={{ opacity: 0, y: 20 }}
  animate={{ opacity: 1, y: 0 }}
  exit={{ opacity: 0, y: -20 }}
  transition={{ duration: 0.3 }}
>
  Page content
</motion.div>

// Modal entrance
<motion.div
  initial={{ scale: 0.95, opacity: 0 }}
  animate={{ scale: 1, opacity: 1 }}
  transition={{ duration: 0.2, ease: "easeOut" }}
>
  Modal
</motion.div>
```

### Standard Animations

| Purpose | Duration | Easing | Notes |
|---------|----------|--------|-------|
| Hover states | 150ms | ease-out | UI feedback |
| Page transition | 300ms | ease-out | Route change |
| Modal open | 200ms | ease-out | Dialog entrance |
| Dropdown | 150ms | ease-out | Menu appearance |
| Loading | 1000ms loop | linear | Spinner |
| Success toast | 300ms | ease-out | Notification |

---

## Document Control

**Version:** 1.0  
**Last Updated:** March 2026  
**Status:** DRAFT - For Review  
**Created By:** AI Agent  
**Audience:** UI/UX Designers, Frontend Developers, Product Managers

**Review Checklist:**
- [ ] Component library covers all use cases
- [ ] Wireframes match design system
- [ ] Responsive breakpoints are correct
- [ ] Accessibility requirements met
- [ ] Animation performance is optimized
- [ ] Component variants are complete

---

*End of Document*
