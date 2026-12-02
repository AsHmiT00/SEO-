const button = document.getElementById("analyze");

const urlInput = document.getElementById("url");

const loading = document.getElementById("loading");

const result = document.getElementById("result");

button.onclick = async () => {

    const url = urlInput.value.trim();

    if (!url) {

        alert("Please enter a website URL.");

        return;

    }

    loading.style.display = "block";

    result.innerHTML = "";

    button.disabled = true;

    try {

        const response = await fetch("/audit", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                url: url
            })

        });

        const data = await response.json();

        loading.style.display = "none";

        button.disabled = false;

        if (!data.success) {

            result.innerHTML = `

                <div class="error">

                    <h2>Audit Failed</h2>

                    <p>Something went wrong.</p>

                </div>

            `;

            return;

        }

        result.innerHTML = `

            <div class="report-card">

                <h2>SEO Audit Completed</h2>

                <hr>

                <p><strong>Audit ID:</strong> ${data.audit_id}</p>

                <p><strong>SEO Score:</strong> ${data.score}</p>

                <p><strong>Grade:</strong> ${data.grade}</p>

                <hr>

                <a href="${data.html}" target="_blank">

                    View HTML Report

                </a>

                <br><br>

                <a href="${data.pdf}" target="_blank">

                    Download PDF Report

                </a>

                <br><br>

                <a href="${data.json}" target="_blank">

                    View JSON Report

                </a>

            </div>

        `;

    }

    catch (err) {

        loading.style.display = "none";

        button.disabled = false;

        console.error(err);

        result.innerHTML = `

            <div class="error">

                <h2>Server Error</h2>

                <p>Unable to connect to the backend.</p>

            </div>

        `;

    }

};
// ==========================================
// Batch / Competitor Audit
// ==========================================

const batchButton = document.getElementById("analyze-batch");
const batchUrlsInput = document.getElementById("batch-urls");
const batchLabelInput = document.getElementById("batch-label");
const batchLoading = document.getElementById("batch-loading");
const batchResult = document.getElementById("batch-result");

function renderBatchRow(item) {

    if (!item.success) {

        return `
            <div class="report-card error">
                <h3>${item.url} (${item.role})</h3>
                <p>Audit failed: ${item.error}</p>
            </div>
        `;
    }

    return `
        <div class="report-card">
            <h3>${item.url} (${item.role})</h3>
            <p><strong>Score:</strong> ${item.score} &nbsp; <strong>Grade:</strong> ${item.grade}</p>
            <a href="${item.html}" target="_blank">View HTML</a> &nbsp;
            <a href="${item.pdf}" target="_blank">Download PDF</a> &nbsp;
            <a href="${item.json}" target="_blank">View JSON</a>
        </div>
    `;
}

batchButton.onclick = async () => {

    const lines = batchUrlsInput.value
        .split("\n")
        .map(u => u.trim())
        .filter(u => u.length > 0);

    if (lines.length === 0) {
        alert("Enter at least one URL (your site on the first line).");
        return;
    }

    const primaryUrl = lines[0];
    const label = batchLabelInput.value.trim() || null;

    batchLoading.style.display = "block";
    batchResult.innerHTML = "";
    batchButton.disabled = true;

    try {

        const response = await fetch("/audits/batch", {

            method: "POST",

            headers: {
                "Content-Type": "application/json"
            },

            body: JSON.stringify({
                urls: lines,
                primary_url: primaryUrl,
                batch_label: label
            })

        });

        const data = await response.json();

        batchLoading.style.display = "none";
        batchButton.disabled = false;

        if (!response.ok) {

            batchResult.innerHTML = `
                <div class="error">
                    <h2>Batch Audit Failed</h2>
                    <p>${data.detail || "Something went wrong."}</p>
                </div>
            `;
            return;
        }

        const summary = `
            <p><strong>Batch #${data.batch_id}</strong>
            (${data.succeeded}/${data.total} succeeded)</p>
        `;

        batchResult.innerHTML = summary + data.results.map(renderBatchRow).join("");

    }

    catch (err) {

        batchLoading.style.display = "none";
        batchButton.disabled = false;
        console.error(err);

        batchResult.innerHTML = `
            <div class="error">
                <h2>Server Error</h2>
                <p>Unable to connect to the backend.</p>
            </div>
        `;

    }

};
