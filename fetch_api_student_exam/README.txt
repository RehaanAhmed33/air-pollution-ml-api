STUDENT DIRECTORY - FETCH API PRACTICAL
========================================

1. Install Node.js (no npm packages required).
2. Open a terminal in this folder.
3. Run: node server.js
4. Open: http://localhost:3000

REST endpoints:
GET /api/students       -> returns a JSON array of all students
GET /api/students/101   -> returns one student JSON object
GET /api/students/102   -> returns one student JSON object
GET /api/students/103   -> returns one student JSON object
GET /api/students/999   -> returns HTTP 404 and a JSON error
GET /api/health         -> health-check JSON

Student task:
Implement public/app.js. Use fetch() and async/await (or Promises), parse
the JSON response, and dynamically display profile cards. Include loading
and error handling. fetch() is asynchronous; it is not a synchronous call.
