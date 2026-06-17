const express = require("express");
const app = express();
app.use(express.json());

const users = [
  { id: 1, name: "Amit", email: "amit@test.com" },
  { id: 2, name: "Riya", email: "riya@test.com" },
];

const notes = [
  { id: 1, title: "Note 1", content: "Content 1", userId: 1 },
  { id: 2, title: "Note 2", content: "Content 2", userId: 2 },
];

// BUG 1 FIX: was sending undefined variable `userList` instead of `users`
app.get("/users", (req, res) => {
  res.send(users);
});

// BUG 2 FIX: req.params.id is a string; must convert to Number before strict === comparison
app.get("/users/:id", (req, res) => {
  const id = Number(req.params.id);
  const user = users.find((u) => u.id === id);
  if (!user) return res.status(404).send({ error: "User not found" });
  res.send(user);
});

// BUG 3 FIX: function never returned the result
function getUserById(id) {
  return users.find((u) => u.id === id);
}

// BUG 4 FIX: typo `notes.lenght` → `notes.length`
app.get("/notes/count", (req, res) => {
  const total = notes.length;
  res.send({ total });
});

// BUG 5 FIX: fetchExternalData() was not defined and not awaited
// Added a stub and proper await usage
async function fetchExternalData() {
  return { data: "external result" };
}

app.get("/external-data", async (req, res) => {
  const data = await fetchExternalData();
  res.send(data);
});

// BUG 6 FIX: `notes = []` was an assignment (wiped the array!); changed to comparison
app.get("/notes", (req, res) => {
  if (notes.length === 0) {
    console.log("No notes found");
  }
  res.send(notes);
});

// BUG 7 FIX: Math.random() * 1000 produces floats; use Math.floor for integer IDs
function generateNoteId() {
  return Math.floor(Math.random() * 1000);
}

// BUG 8 FIX: `generateNoteId` (no parens) stored the function reference, not a value
// BUG 9 FIX: `!title && !content` only blocked when BOTH missing; use || to catch either
// BUG 10 FIX: moved ID generation inside the handler so each new note gets a fresh ID
app.post("/notes", (req, res) => {
  const { title, content, userId } = req.body;
  if (!title || !content) {
    return res.status(400).send({ error: "Title and content are required" });
  }
  const newNote = {
    id: generateNoteId(),
    title,
    content,
    userId,
  };
  notes.push(newNote);
  res.status(201).send(newNote);
});

// BUG 11 FIX: req.params.id is a string; findIndex with === against number ids always returned -1
// Also added a guard for noteIndex === -1 (note not found)
app.delete("/notes/:id", (req, res) => {
  const id = Number(req.params.id);
  const noteIndex = notes.findIndex((n) => n.id === id);
  if (noteIndex === -1) {
    return res.status(404).send({ error: "Note not found" });
  }
  notes.splice(noteIndex, 1);
  res.send({ message: "Note deleted" });
});

// BUG 12 FIX: `username` was undefined; correct variable from destructuring is `name`
app.put("/users/:id", (req, res) => {
  const id = Number(req.params.id);
  const { name } = req.body;
  const user = users.find((u) => u.id === id);
  if (!user) return res.status(404).send({ error: "User not found" });
  user.name = name;
  res.send(user);
});

// BUG 13 FIX: `n.userId = userId` was assignment inside filter (always truthy, matched everything)
// Changed to strict equality with type coercion via Number()
app.get("/user-notes/:userId", (req, res) => {
  const userId = Number(req.params.userId);
  const userNotes = notes.filter((n) => n.userId === userId);
  res.send(userNotes);
});

// BUG 14 FIX: `||` meant login succeeded if EITHER email OR password matched (huge security hole)
// Changed to && so both must match
app.post("/login", (req, res) => {
  const { email, password } = req.body;
  if (email === "admin@test.com" && password === "123456") {
    res.send({ message: "Login successful" });
  } else {
    res.status(401).send({ message: "Invalid credentials" });
  }
});

// BUG 15 FIX: `users.filter` returns an array, not a single user
// Changed to `users.find`; also `.name` on an array returns undefined
app.get("/profile/:id", (req, res) => {
  const id = Number(req.params.id);
  const user = users.find((u) => u.id === id);
  if (!user) return res.status(404).send({ error: "User not found" });
  res.send(user.name);
});

app.post("/sum", (req, res) => {
  const { a, b } = req.body;
  const total = a + b;
  res.send({ total });
});

// BUG 16 FIX: was logging "port 5000" but listening on 3000 — misleading log corrected
app.listen(3000, () => {
  console.log("Server running on port 3000");
});
