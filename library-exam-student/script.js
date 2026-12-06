/*
 * KMIT - JavaScript Laboratory Examination
 * Campus Library Book Reservation Desk
 * Time: 2 hours | Marks: 50
 * Name: ____________________  Roll number: ____________________
 *
 * Read Exam_Tasks.pdf first. Complete this file only.
 * Comments guide your thinking; they do not contain the solution.
 * The function bodies are intentionally incomplete.
 */

/* ==================== APPLICATION DATA ==================== */

let books = [];
let selectedBook = null;
let reservationCount = 0;

/* ==================== HTML ELEMENTS ==================== */

const loadBtn = document.getElementById("loadBtn");
const loadStatus = document.getElementById("loadStatus");
const bookList = document.getElementById("bookList");
const selectedTitle = document.getElementById("selectedTitle");
const selectedCategory = document.getElementById("selectedCategory");
const selectedAvailability = document.getElementById("selectedAvailability");
const studentName = document.getElementById("studentName");
const checkBtn = document.getElementById("checkBtn");
const reserveBtn = document.getElementById("reserveBtn");
const statusMessage = document.getElementById("status");
const historyList = document.getElementById("historyList");
const reservationCountDisplay = document.getElementById("reservationCount");

/* ==================== Q1 AND Q2: LOAD BOOKS ==================== */

async function loadBooks() {
    // TODO Q2: Show the loading message and temporarily disable Load Books.
    // Hint: Clear the previous message styles before a fresh attempt.

    try {
        // TODO Q1: Request the local JSON file and wait for the response.
        // Hint: The file path replaces the internet URL used in class.
        // The file is in the same folder as index.html.

        // TODO Q1: Check whether the response was successful.
        // Hint: A missing file may return a response rather than reject.

        // TODO Q1: Read the response body and store the resulting data.
        // Hint: Reading the body is also an asynchronous operation.

        // TODO Q2: Send the book array to the rendering function.
        // Then display the actual number loaded. Keep Load Books disabled.
    } catch (error) {
        // TODO Q1: Display the error message required in the task sheet.
        // TODO Q2: Allow another loading attempt after a failure.
    }
}

/* ==================== Q3: RENDER BOOKS ==================== */

function renderBooks(bookArray) {
    // TODO: Remove any earlier catalogue buttons.
    // Hint: Loop through the received array and create one button per book.
    // Build each button's label from that book's properties.
    // Clicking it should select that book and pass the display callback.
}

/* ==================== Q4: SELECT WITH A CALLBACK ==================== */

function selectBook(book, callback) {
    // TODO: Remember the selected book and invoke the received callback.
    // Hint: Give the callback the information it needs to display details.
    // Enable the two action buttons and clear the previous action message.
}

/* ==================== Q5: SHOW DETAILS ==================== */

function showBookDetails(book) {
    // TODO: Replace the title, category, and availability shown on the page.
    // Hint: Convert the availability boolean into a readable label.
}

/* ==================== Q6: AVAILABILITY PROMISE ==================== */

function checkAvailability(book) {
    // TODO: Return a Promise representing the simulated check.
    // Hint: Decide success or failure only after the required timer delay.
    // Use the book's availability value to choose the outcome.
    // Do not change the page in this function.
}

/* ==================== Q7: CHECK BUTTON HANDLER ==================== */

function handleAvailabilityCheck() {
    // TODO: Show the pending message and prevent conflicting button clicks.
    // Call the availability function for the selected book.
    // Hint: Handle the two Promise outcomes using separate handlers.
    // Show the correct message style and restore controls after either outcome.
}

/* ==================== Q8: VALIDATE THE NAME ==================== */

function getStudentName() {
    // TODO: Read the name and ignore spaces at its ends.
    // Hint: Return an empty string for an invalid name and show an error.
    // Return the cleaned name when it is valid.
}

/* ==================== Q9: RESERVE WITH ASYNC / AWAIT ==================== */

async function reserveBook() {
    // TODO: Validate the name before starting the asynchronous work.
    // Hint: Stop early when validation fails.
    // Show the pending message and temporarily disable the specified controls.

    try {
        // TODO: Wait for the availability check to finish successfully.
        // Then show the reservation message and add a history entry.
    } catch (error) {
        // TODO: Display the failed check's message using the error style.
    }

    // TODO: Restore controls after either result.
}

/* ==================== Q10: RESERVATION HISTORY ==================== */

function addReservation(book, name) {
    // TODO: Create one history item without removing previous items.
    // Hint: Update both the stored count and the count shown on the page.
    // Clear the name input only after a successful reservation.
}

/* ==================== CONNECT BUTTON EVENTS ==================== */

// TODO Q2: Connect Load Books to its handler.
// TODO Q7: Connect Check Availability to its handler.
// TODO Q9: Connect Reserve Book to its handler.
// Hint: Each click needs one listener. Repeated clicks must not add listeners.

/* ==================== OPTIONAL HELPER FUNCTIONS ==================== */

// You may write helpers to update message styles or disable/enable controls.

/* ==================== PART B: WRITTEN ANSWERS ====================

B1.

B2.

B3.

B4.

B5.

*/
