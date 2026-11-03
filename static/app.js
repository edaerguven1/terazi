async function loadRuns() {
    const message = document.getElementById("status-message");
    const tableBody = document.getElementById("runs-body");

    try {
        const response = await fetch("/runs");

        if (!response.ok) {
            throw new Error(`HTTP ${response.status}`);
        }

        const runs = await response.json();
        tableBody.replaceChildren();

        for (const run of runs) {
            const row = document.createElement("tr");

            for (const value of [
                run.id,
                run.model_id,
                run.benchmark_id,
                run.status,
            ]) {
                const cell = document.createElement("td");
                cell.textContent = value;
                row.appendChild(cell);
            }
            const actionCell = document.createElement("td");
            const button = document.createElement("button");

            button.type = "button";
            button.textContent = "Sonuçlar";

            button.addEventListener("click", () => {
                loadRunResults(run.id);
            });

            actionCell.appendChild(button);
            row.appendChild(actionCell);

            tableBody.appendChild(row);
        }

        message.textContent = runs.length === 0
            ? "Henüz kayıtlı koşu yok."
            : `${runs.length} koşu listelendi.`;
    } catch {
        message.textContent =
            "Koşular yüklenemedi. Sayfayı yenileyerek tekrar deneyin.";
    }
}
async function loadRunResults(runId) {
    const section = document.getElementById("run-results");
    const title = document.getElementById("results-title");
    const message = document.getElementById("results-message");
    const summary = document.getElementById("results-summary");

    section.hidden = false;
    section.dataset.runId = String(runId);
    title.textContent = `Koşu ${runId} sonuçları`;
    message.textContent = "Sonuçlar yükleniyor...";
    summary.replaceChildren();

    try {
        const response = await fetch(`/runs/${runId}/results`);
        const data = await response.json();

        if (section.dataset.runId !== String(runId)) {
            return;
        }

        if (!response.ok) {
            message.textContent =
                typeof data.detail === "string"
                    ? data.detail
                    : "Sonuçlar alınamadı.";
            return;
        }

        const percent = (value) =>
            (value * 100).toLocaleString("tr-TR", {
                maximumFractionDigits: 1,
            }) + "%";

        let intervalText = "Hesaplanamadı";

        if (data.confidence_interval !== null) {
            const [lower, upper] = data.confidence_interval;
            intervalText = `${percent(lower)} – ${percent(upper)}`;
        }

        const fields = [
            ["Toplam soru", data.total],
            ["Doğru", data.correct],
            ["Yanlış", data.wrong],
            ["Geçersiz yanıt", data.invalid],
            ["Doğruluk", percent(data.accuracy)],
            ["Geçersiz yanıt oranı", percent(data.invalid_rate)],
            ["%95 güven aralığı", intervalText],
        ];

        for (const [label, value] of fields) {
            const term = document.createElement("dt");
            const description = document.createElement("dd");

            term.textContent = label;
            description.textContent = value;

            summary.append(term, description);
        }

        message.textContent =
            data.confidence_interval_note ?? "Sonuçlar yüklendi.";
    } catch {
        if (section.dataset.runId === String(runId)) {
            message.textContent =
                "Sonuçlar yüklenemedi. Yeniden deneyin.";
        }
    }
}

loadRuns();