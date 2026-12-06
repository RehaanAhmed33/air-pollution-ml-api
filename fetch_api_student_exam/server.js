// Student Directory REST API - built-in Node.js modules only
// Run: node server.js | Open: http://localhost:3000
const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const PORT = 3000;
const students = [
  { id: 101, name: 'Amit Verma', roll: 'CS1001', branch: 'Computer Science', email: 'amit.verma@example.com', photo: 'https://i.pravatar.cc/160?img=12' },
  { id: 102, name: 'Priya Singh', roll: 'EC1002', branch: 'Electronics', email: 'priya.singh@example.com', photo: 'https://i.pravatar.cc/160?img=47' },
  { id: 103, name: 'Rohan Mehta', roll: 'ME1003', branch: 'Mechanical', email: 'rohan.mehta@example.com', photo: 'https://i.pravatar.cc/160?img=11' }
];
function json(res, code, value) {
  res.writeHead(code, { 'Content-Type': 'application/json; charset=utf-8', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' });
  res.end(JSON.stringify(value, null, 2));
}
const appFiles = { '/': 'index.html', '/index.html': 'index.html', '/style.css': 'style.css', '/app.js': 'app.js' };
http.createServer((req, res) => {
  const url = new URL(req.url, `http://${req.headers.host || 'localhost'}`);
  if (req.method !== 'GET') return json(res, 405, { error: 'Use GET.' });
  if (url.pathname === '/api/health') return json(res, 200, { status: 'OK', message: 'Student Directory API is running' });
  if (url.pathname === '/api/students') return json(res, 200, students);
  const match = url.pathname.match(/^\/api\/students\/(\d+)$/);
  if (match) {
    const student = students.find(s => s.id === Number(match[1]));
    return student ? json(res, 200, student) : json(res, 404, { error: `Student with ID ${match[1]} was not found.` });
  }
  const file = appFiles[url.pathname];
  if (file) {
    const target = path.join(__dirname, 'public', file);
    return fs.readFile(target, (err, data) => {
      if (err) return json(res, 404, { error: 'Frontend file not found.' });
      const type = file.endsWith('.html') ? 'text/html; charset=utf-8' : file.endsWith('.css') ? 'text/css; charset=utf-8' : 'text/javascript; charset=utf-8';
      res.writeHead(200, { 'Content-Type': type }); res.end(data);
    });
  }
  return json(res, 404, { error: 'Route not found.' });
}).listen(PORT, () => console.log(`Student Directory: http://localhost:${PORT}`));
