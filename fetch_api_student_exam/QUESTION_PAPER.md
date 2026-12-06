# JavaScript Practical Examination: Fetch API and REST Services

**Topic:** Student Directory — consuming JSON from a Node.js REST API  
**Duration:** 90 minutes  **Maximum marks:** 50

## Scenario
A college wants a Student Directory webpage. A Node.js server is supplied and exposes student records through REST endpoints. Your task is to write JavaScript that requests the records, reads the JSON response and displays each student in a profile card.

**Terminology:** `fetch()` is asynchronous. Use `async/await` or Promise methods (`.then()` / `.catch()`). Do not use blocking synchronous XHR.

## Student tasks

1. **Fetch all students — 15 marks**  
   When “Load All Students” is clicked, send `GET /api/students`, check `response.ok`, parse the JSON array and display all records.

2. **Render student cards — 15 marks**  
   Dynamically create a card for each student. Display the photo, name, roll number, branch and email. The values must come from the API response, not hard-coded frontend data.

3. **Fetch one student by ID — 10 marks**  
   Read the ID entered by the user. On “Get Student”, request `/api/students/:id` and display the matching student's details. For example, ID `102` returns Priya Singh.

4. **Loading and error handling — 6 marks**  
   Show a loading message while the request is pending. Handle invalid IDs (404) and network errors with helpful messages. Clear old cards before showing new results.

5. **Code quality — 4 marks**  
   Use event listeners, meaningful variable names, reusable functions and readable code.

## API documentation

| Method and endpoint | Expected response |
|---|---|
| `GET /api/students` | JSON array of all students |
| `GET /api/students/102` | One student object |
| `GET /api/students/999` | HTTP 404 with JSON error |
| `GET /api/health` | JSON health status |

Example JSON record:

```json
{
  "id": 101,
  "name": "Amit Verma",
  "roll": "CS1001",
  "branch": "Computer Science",
  "email": "amit.verma@example.com",
  "photo": "https://i.pravatar.cc/160?img=12"
}
```

## Test cases
- Load all: exactly three student cards appear.
- Search ID 102: only Priya Singh appears.
- Search ID 999: a student-not-found message appears.
- Load all again: cards are replaced, not duplicated.
- Stop the server and retry: a friendly network error appears.

## Instructions
Run `node server.js`, then open `http://localhost:3000`. The supplied HTML and CSS are ready. Complete only `public/app.js` and submit it.

## Mark distribution

| Task | Marks |
|---|---:|
| Fetch and parse JSON | 15 |
| Dynamic card rendering | 15 |
| Fetch by ID | 10 |
| Loading and error handling | 6 |
| Code quality | 4 |
| **Total** | **50** |
