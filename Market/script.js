function loadStockData() {

    let url = "https://www.alphavantage.co/query?function=TIME_SERIES_DAILY_ADJUSTED&symbol=IBM&apikey=demo";

    let message = document.getElementById("message");

    let output = document.getElementById("stockData");

    message.innerHTML = "Loading stock data...";

    output.innerHTML = "";

    fetch(url)

    .then(response => response.text())

    .then(data => {

        let stock = JSON.parse(data);

        let timeSeries = stock["Time Series (Daily)"];

        if (!timeSeries) {

            message.innerHTML =
                stock["Error Message"] ||
                stock["Note"] ||
                stock["Information"] ||
                "Stock data is unavailable.";

            return;

        }

        let dates = Object.keys(timeSeries).slice(0, 10);

        let result = "";

        dates.forEach(date => {

            let record = timeSeries[date];

            result += `
                <tr>
                    <td>${date}</td>
                    <td>${record["1. open"]}</td>
                    <td>${record["2. high"]}</td>
                    <td>${record["3. low"]}</td>
                    <td>${record["4. close"]}</td>
                    <td>${record["5. adjusted close"]}</td>
                    <td>${record["6. volume"]}</td>
                </tr>
            `;

        });

        output.innerHTML = result;

        message.innerHTML =
            "Stock data loaded successfully!";

    })

    .catch(error => {

        message.innerHTML =
            "Error loading stock data: " + error.message;

    });

}