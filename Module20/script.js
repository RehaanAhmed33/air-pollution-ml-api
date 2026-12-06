function loadStudents() {

    fetch("students.json")
    // fetch("https://raw.githubusercontent.com/username/repository/branch/students.json")

    .then(response => {
        if (!response.ok) {
            throw new Error("Unable to load JSON file");
        }
        return response.text();

    })

    .then(data => {
        let students = JSON.parse(data);
        let output = "";
        students.forEach(student => {
            output += `
                <tr>
                    <td>${student.id}</td>
                    <td>${student.name}</td>
                    <td>${student.department}</td>
                    <td>${student.marks}</td>
                </tr>
            `;
        });

        document.getElementById("studentData").innerHTML = output;

        document.getElementById("message").innerHTML =
            "Student data loaded successfully!";

    })

    .catch(error => {

        document.getElementById("message").innerHTML =
            error.message;

    });

}