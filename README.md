# NoteFlow — Notes Management System

> A full-stack notes app with Flask REST API, SQLite with FTS5 full-text search, and a zero-build React frontend.

---

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                    Browser (React)                   │
│  ┌──────────┐  ┌───────────┐  ┌──────────────────┐  │
│  │ Sidebar  │  │ Note Grid │  │   Modals/Forms   │  │
│  │ Tags/Nav │  │ Cards+Pin │  │ Create/Edit/View │  │
│  └──────────┘  └───────────┘  └──────────────────┘  │
└──────────────────────┬──────────────────────────────┘
                       │ HTTP/JSON
           ┌───────────▼──────────────┐
           │    Flask REST API        │
           │  /api/notes   CRUD       │
           │  /api/notes?q= Search    │
           │  /api/notes/:id/pin      │
           │  /api/tags               │
           └───────────┬──────────────┘
                       │ SQLite3
           ┌───────────▼──────────────┐
           │    notes.db              │
           │  ┌─────────────────┐     │
           │  │  notes (table)  │     │
           │  │  notes_fts      │     │  ← FTS5 virtual table
           │  │  (triggers)     │     │
           │  └─────────────────┘     │
           └──────────────────────────┘
```

---

## Database Design

### `notes` Table

| Column       | Type    | Constraints              | Description                  |
|--------------|---------|--------------------------|------------------------------|
| `id`         | TEXT    | PRIMARY KEY              | UUID v4                      |
| `title`      | TEXT    | NOT NULL                 | Note title (max 200 chars)   |
| `content`    | TEXT    | NOT NULL, DEFAULT ''     | Note body (max 50k chars)    |
| `pinned`     | INTEGER | NOT NULL, DEFAULT 0      | 0 = unpinned, 1 = pinned     |
| `tags`       | TEXT    | NOT NULL, DEFAULT ''     | Comma-separated tag list     |
| `created_at` | TEXT    | NOT NULL                 | ISO 8601 UTC timestamp       |
| `updated_at` | TEXT    | NOT NULL                 | ISO 8601 UTC timestamp       |

### Full-Text Search

A `notes_fts` FTS5 virtual table mirrors `title` + `content` from the `notes` table. Three auto-maintained triggers (`notes_ai`, `notes_au`, `notes_ad`) keep the index in sync on every INSERT, UPDATE, and DELETE — zero maintenance required.

---

## REST API Reference

Base URL: `http://localhost:5000/api`

### List / Search Notes
```
GET /notes
GET /notes?q=keyword          # full-text search
GET /notes?tag=work           # filter by tag
GET /notes?pinned=true        # pinned only
```
Response: `{ notes: [...], total: N }`

### Get Single Note
```
GET /notes/:id
```
Response: `{ id, title, content, pinned, tags, created_at, updated_at }`

### Create Note
```
POST /notes
Content-Type: application/json

{
  "title": "My Note",        // required, 1–200 chars
  "content": "...",          // optional
  "tags": ["work", "q3"],    // optional, max 10
  "pinned": false            // optional
}
```
Response: `201 Created` with full note object

### Update Note
```
PUT /notes/:id
Content-Type: application/json

{
  "title": "Updated Title",
  "content": "...",
  "tags": ["updated"],
  "pinned": true
}
```
`updated_at` is set automatically.

### Toggle Pin
```
PATCH /notes/:id/pin
```
Flips `pinned` between true/false. Returns updated note.

### Delete Note
```
DELETE /notes/:id
```
Response: `200 { message: "Note deleted successfully" }`

### List Tags
```
GET /tags
```
Response: `{ tags: ["ideas", "meetings", "work"] }`

### Health Check
```
GET /health
```
Response: `{ status: "ok", timestamp: "..." }`

### Error Responses

| Status | Body                              | Reason                  |
|--------|-----------------------------------|-------------------------|
| 404    | `{ "error": "Note not found" }`   | ID doesn't exist        |
| 422    | `{ "errors": { "title": "..." }}` | Validation failure      |
| 500    | `{ "error": "..." }`              | Internal server error   |

---

## Setup & Running

### Prerequisites
- Python 3.8+
- pip

### 1. Install dependencies
```bash
pip install flask flask-cors
```

### 2. Start the backend
```bash
python notes-app-backend.py
```
The server starts on `http://localhost:5000`. The SQLite database (`notes.db`) is created automatically in the same directory.

### 3. Open the frontend
Open `notes-app-frontend.html` directly in your browser — no build step needed.

> The frontend is a zero-dependency single HTML file using ES Modules from a CDN. React 18 is loaded from `esm.sh`.

---

## Features

### Core Features
- ✅ **Create** notes with title, content, and tags
- ✅ **List** all notes sorted by most recently updated
- ✅ **View** full note with metadata
- ✅ **Edit** title, content, and tags (`updated_at` auto-refreshes)
- ✅ **Delete** with confirmation dialog
- ✅ **Search** by title and content (FTS5 full-text search)
- ✅ **Filter** by tag from the sidebar
- ✅ **Validation** with inline error messages

### Bonus Features
- ✅ **Tags** — add/remove tags per note, filter by tag in sidebar
- ✅ **Pin notes** — pinned notes appear at top with gold accent bar
- ✅ **Auto-save indicator** — shows draft-saved feedback while typing a new note
- ✅ **AI Summary** — one-click AI-powered summary via Anthropic API (in view modal)
- ✅ **Responsive UI** — mobile sidebar toggle, adaptive grid

### UX Details
- Loading spinner while fetching
- Empty state for no notes / no search results
- Search results highlight matching text in titles and previews
- Keyboard shortcuts: `Ctrl+Enter` to save, `Esc` to close
- Relative timestamps ("2h ago", "yesterday") that show full date on hover
- Toast notifications for create / update / delete / pin actions

---

## Project Structure

```
notes-app/
├── notes-app-backend.py    # Flask API (self-contained)
├── notes-app-frontend.html # React SPA (no build required)
└── notes.db                # SQLite database (auto-created)
```

---

## Design Decisions

**Why FTS5 over LIKE queries?**
SQLite's FTS5 module indexes token positions which makes search fast and accurate regardless of note size. LIKE `%keyword%` can't use indexes and would scan every row. FTS5 triggers keep the index automatically in sync.

**Why comma-separated tags instead of a join table?**
For the scope of this app, a join table adds complexity without meaningful benefit. Tags are always read/written with the note they belong to, so storing them as CSV in the notes table is simpler, faster, and sufficient. Splitting to a join table is a straightforward migration if needed later.

**Why a single-file frontend?**
A zero-build frontend means zero setup — open the file and it works. It also makes submission and review easier. The trade-off (no TypeScript, no bundling) is acceptable for an assignment scope.

**Why UUID v4 for IDs?**
UUIDs avoid predictable sequential IDs, are safe to generate client-side if needed later, and never collide in distributed scenarios.
