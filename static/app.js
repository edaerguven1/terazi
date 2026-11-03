// Bu sayfa yalnızca kayıtları okur; değerlendirme veya model çağrısı başlatmaz.
const state = {
    runs: [],
    models: new Map(),
    benchmarks: new Map(),
    progress: new Map(),
    summaries: new Map(),
};
const statusLabels = {
    pending: "Bekliyor", queued: "Kuyrukta", running: "Çalışıyor",
    completed: "Tamamlandı", failed: "Başarısız",
};
const percent = (value) => (value * 100).toLocaleString("tr-TR", {
    maximumFractionDigits: 1,
}) + "%";

async function readJson(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

function makeCell(label) {
    const cell = document.createElement("td");
    cell.dataset.label = label;
    return cell;
}

function openRun(runId) {
    activateTab("runs-tab");
    loadRunResults(runId);
}

function renderRuns() {
    const body = document.getElementById("runs-body");
    const search = document.getElementById("run-search").value.trim().toLocaleLowerCase("tr-TR");
    const modelId = document.getElementById("model-filter").value;
    const status = document.getElementById("status-filter").value;
    const selectedId = document.getElementById("run-results").dataset.runId;
    const visible = state.runs.filter((run) => {
        const text = [run.id, `koşu ${run.id}`, state.models.get(run.model_id),
            state.benchmarks.get(run.benchmark_id), statusLabels[run.status]]
            .join(" ").toLocaleLowerCase("tr-TR");
        return (!modelId || String(run.model_id) === modelId)
            && (!status || run.status === status) && (!search || text.includes(search));
    });
    body.replaceChildren();
    for (const run of visible) {
        const row = document.createElement("tr");
        row.dataset.runId = String(run.id);
        row.classList.toggle("is-selected", selectedId === String(run.id));
        const runCell = makeCell("Koşu");
        const button = document.createElement("button");
        button.type = "button";
        button.className = "run-button";
        button.textContent = `Koşu ${run.id}`;
        button.setAttribute("aria-label", `Koşu ${run.id} sonuçlarını incele`);
        button.setAttribute("aria-controls", "run-results");
        button.setAttribute("aria-pressed", String(selectedId === String(run.id)));
        button.addEventListener("click", () => openRun(run.id));
        runCell.appendChild(button);
        row.appendChild(runCell);
        for (const [label, name, id] of [
            ["Model", state.models.get(run.model_id) ?? `Model ${run.model_id}`, run.model_id],
            ["Kıyaslama seti", state.benchmarks.get(run.benchmark_id) ?? `Set ${run.benchmark_id}`, run.benchmark_id],
        ]) {
            const cell = makeCell(label);
            const title = document.createElement("span");
            title.className = "cell-name";
            title.textContent = name;
            const identity = document.createElement("small");
            identity.className = "cell-id";
            identity.textContent = `ID ${id}`;
            cell.append(title, identity);
            row.appendChild(cell);
        }
        const statusCell = makeCell("Durum");
        const badge = document.createElement("span");
        badge.className = "status-badge";
        badge.dataset.status = run.status;
        badge.textContent = statusLabels[run.status] ?? run.status;
        statusCell.appendChild(badge);
        row.appendChild(statusCell);
        const progressCell = makeCell("İlerleme");
        progressCell.className = "progress-cell";
        const progress = state.progress.get(run.id);
        if (progress) {
            const group = document.createElement("div");
            if (progress.total_questions > 0) {
                const bar = document.createElement("progress");
                bar.max = progress.total_questions;
                bar.value = progress.answered_questions;
                bar.setAttribute("aria-label", `Koşu ${run.id}: cevaplanan soru sayısı`);
                group.appendChild(bar);
            }
            const count = document.createElement("span");
            count.className = "progress-count";
            count.textContent = `${progress.answered_questions}/${progress.total_questions}`;
            group.appendChild(count);
            progressCell.appendChild(group);
        } else {
            progressCell.textContent = "—";
        }
        row.appendChild(progressCell);
        const accuracyCell = makeCell("Doğruluk");
        accuracyCell.className = "accuracy-value";
        const result = state.summaries.get(run.id);
        accuracyCell.textContent = result ? percent(result.accuracy) : "—";
        row.appendChild(accuracyCell);
        body.appendChild(row);
    }
    document.getElementById("status-message").textContent = state.runs.length === 0
        ? "Henüz kayıtlı koşu yok."
        : visible.length === 0 ? "Aramana veya filtrelerine uyan koşu bulunamadı."
        : `${state.runs.length} koşudan ${visible.length} tanesi gösteriliyor.`;
}

function fillSelect(select, pairs, placeholder) {
    const previous = select.value;
    select.replaceChildren(new Option(placeholder, ""));
    for (const [id, name] of pairs) select.add(new Option(name, String(id)));
    if ([...select.options].some((option) => option.value === previous)) select.value = previous;
}

async function loadRuns() {
    const refresh = document.getElementById("refresh-runs");
    refresh.disabled = true;
    document.getElementById("status-message").textContent = "Koşular yükleniyor…";
    try {
        const [runs, models, benchmarks] = await Promise.all([
            readJson("/runs"), readJson("/models").catch(() => []),
            readJson("/benchmarks").catch(() => []),
        ]);
        state.runs = runs;
        state.models = new Map(models.map((item) => [item.id, item.name]));
        state.benchmarks = new Map(benchmarks.map((item) => [item.id, item.name]));
        state.progress.clear();
        state.summaries.clear();
        fillSelect(document.getElementById("model-filter"),
            [...new Set(runs.map((run) => run.model_id))].map((id) => [id, state.models.get(id) ?? `Model ${id}`]), "Tüm modeller");
        fillSelect(document.getElementById("comparison-benchmark"),
            [...new Set(runs.filter((run) => run.status === "completed").map((run) => run.benchmark_id))]
                .map((id) => [id, state.benchmarks.get(id) ?? `Set ${id}`]), "Bir kıyaslama seti seç");
        for (const [id, count] of [
            ["total-runs", runs.length],
            ["completed-runs", runs.filter((run) => run.status === "completed").length],
            ["active-runs", runs.filter((run) => ["running", "queued"].includes(run.status)).length],
            ["failed-runs", runs.filter((run) => run.status === "failed").length],
        ]) document.getElementById(id).textContent = count;
        document.getElementById("run-count").textContent = runs.length;
        renderRuns();
        renderComparison();
        await Promise.all(runs.map(async (run) => {
            const [progress, summary] = await Promise.all([
                readJson(`/runs/${run.id}/progress`).catch(() => null),
                run.status === "completed" ? readJson(`/runs/${run.id}/results`).catch(() => null) : null,
            ]);
            if (progress) state.progress.set(run.id, progress);
            if (summary) state.summaries.set(run.id, summary);
        }));
        renderRuns();
        document.getElementById("last-updated").textContent =
            `Son güncelleme: ${new Date().toLocaleTimeString("tr-TR")}`;
    } catch {
        document.getElementById("status-message").textContent = "Koşular yüklenemedi. Yenile düğmesiyle tekrar deneyebilirsin.";
        document.getElementById("last-updated").textContent = "Güncelleme başarısız";
    } finally {
        refresh.disabled = false;
    }
}

// Aynı set için farklı model kaydı yoksa karşılaştırma sonucu üretmeyiz.
function renderComparison() {
    const benchmarkId =
        document.getElementById("comparison-benchmark").value;
    const message = document.getElementById("comparison-message");

    const runs = state.runs.filter(
        (run) =>
            run.status === "completed" &&
            String(run.benchmark_id) === benchmarkId
    );

    const options = runs.map((run) => [
        run.id,
        `Koşu ${run.id} — ${
            state.models.get(run.model_id) ?? `Model ${run.model_id}`
        }`,
    ]);

    for (const id of ["comparison-first", "comparison-second"]) {
        const select = document.getElementById(id);
        fillSelect(select, options, "Bir koşu seç");
        select.disabled = runs.length < 2;
    }

    document.getElementById("compare-runs").disabled = true;
    document.getElementById("comparison-results").replaceChildren();
    document.getElementById("comparison-candidates").replaceChildren();

    if (!benchmarkId) {
        message.textContent =
            "Önce bir kıyaslama seti seç.";
    } else if (runs.length < 2) {
        message.textContent =
            "Bu sette karşılaştırılabilecek iki tamamlanmış koşu yok.";
    } else {
        message.textContent =
            "İki farklı koşu seç. Yöntem ve soru eşleşmesini API denetleyecek.";
    }
}

function updateCompareButton() {
    const firstId = document.getElementById("comparison-first").value;
    const secondId = document.getElementById("comparison-second").value;

    document.getElementById("compare-runs").disabled =
        !firstId || !secondId || firstId === secondId;

    document.getElementById("comparison-results").replaceChildren();
}

async function compareSelectedRuns() {
    const firstSelect = document.getElementById("comparison-first");
    const secondSelect = document.getElementById("comparison-second");
    const benchmarkSelect = document.getElementById("comparison-benchmark");
    const button = document.getElementById("compare-runs");
    const message = document.getElementById("comparison-message");
    const results = document.getElementById("comparison-results");

    const firstId = firstSelect.value;
    const secondId = secondSelect.value;
    const benchmarkId = benchmarkSelect.value;

    if (!firstId || !secondId || firstId === secondId) {
        return;
    }

    const selectionMatches = () =>
        firstSelect.value === firstId &&
        secondSelect.value === secondId &&
        benchmarkSelect.value === benchmarkId;

    button.disabled = true;
    results.replaceChildren();
    message.textContent = "Koşular kontrol ediliyor…";

    try {
        const response = await fetch(
            `/runs/${firstId}/compare/${secondId}`
        );
        const data = await response.json();

        if (!selectionMatches()) {
            return;
        }

        if (!response.ok) {
            message.textContent =
                typeof data.detail === "string"
                    ? data.detail
                    : "Karşılaştırma yapılamadı.";
            return;
        }

        renderComparisonTable(data);

        message.textContent =
            data.first.model_id === data.second.model_id
                ? "Aynı modelin iki koşusu gösteriliyor. Set, yöntem ve sorular eşleşiyor."
                : "Set, yöntem ve sorular eşleşiyor. İki modelin sonuçları hazır.";
    } catch {
        if (selectionMatches()) {
            message.textContent =
                "Karşılaştırma isteği tamamlanamadı. Yeniden deneyebilirsin.";
        }
    } finally {
        if (selectionMatches()) {
            button.disabled = false;
        }
    }
}

function renderComparisonTable(data) {
    const results = document.getElementById("comparison-results");
    const first = data.first;
    const second = data.second;

    const intervalText = (report) => {
        const [lower, upper] = report.confidence_interval;
        return `${percent(lower)} – ${percent(upper)}`;
    };

    const rows = [
        ["Toplam soru", first.total, second.total],
        ["Doğru", first.correct, second.correct],
        ["Yanlış", first.wrong, second.wrong],
        ["Geçersiz yanıt", first.invalid, second.invalid],
        ["Doğruluk", percent(first.accuracy), percent(second.accuracy)],
        [
            "Geçersiz yanıt oranı",
            percent(first.invalid_rate),
            percent(second.invalid_rate),
        ],
        ["%95 güven aralığı", intervalText(first), intervalText(second)],
    ];

    const table = document.createElement("table");
    table.className = "comparison-table";

    const caption = document.createElement("caption");
    caption.textContent = "Koşu sonuçlarının karşılaştırması";
    table.appendChild(caption);

    const head = document.createElement("thead");
    const headingRow = document.createElement("tr");

    for (const label of [
        "Ölçüt",
        `Koşu ${first.run_id} — ${
            state.models.get(first.model_id) ?? `Model ${first.model_id}`
        }`,
        `Koşu ${second.run_id} — ${
            state.models.get(second.model_id) ?? `Model ${second.model_id}`
        }`,
    ]) {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        headingRow.appendChild(cell);
    }

    head.appendChild(headingRow);
    table.appendChild(head);

    const body = document.createElement("tbody");

    for (const [label, firstValue, secondValue] of rows) {
        const row = document.createElement("tr");
        const heading = document.createElement("th");
        heading.scope = "row";
        heading.textContent = label;
        row.appendChild(heading);

        for (const value of [firstValue, secondValue]) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.appendChild(cell);
        }

        body.appendChild(row);
    }

    table.appendChild(body);
    results.replaceChildren(table);
}

function activateTab(id) {
    if (id !== "runs-tab") closeReport(false);
    for (const tab of document.querySelectorAll('[role="tab"]')) {
        const selected = tab.id === id;
        tab.setAttribute("aria-selected", String(selected));
        tab.tabIndex = selected ? 0 : -1;
        document.getElementById(tab.getAttribute("aria-controls")).hidden = !selected;
    }
}

async function loadRunResults(runId) {
    const section = document.getElementById("run-results");
    const title = document.getElementById("results-title");
    const message = document.getElementById("results-message");
    const summary = document.getElementById("results-summary");

    section.hidden = false;
    document.querySelector(".report-column").classList.add("is-open");
    section.dataset.runId = String(runId);
    title.textContent = `Koşu #${String(runId).padStart(2, "0")}`;
    message.textContent = "Sonuçlar yükleniyor...";
    message.dataset.tone = "neutral";
    summary.replaceChildren();
    for (const row of document.querySelectorAll("#runs-body tr")) {
        const selected = row.dataset.runId === String(runId);
        row.classList.toggle("is-selected", selected);
        row.querySelector(".run-button").setAttribute("aria-pressed", String(selected));
    }
    if (window.matchMedia("(max-width: 760px)").matches) {
        document.getElementById("close-report").focus();
    }

    try {
        const response = await fetch(`/runs/${runId}/results`);
        const data = await response.json();

        if (section.dataset.runId !== String(runId)) {
            return;
        }

        if (!response.ok) {
            message.dataset.tone = "error";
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
            ["Doğruluk", percent(data.accuracy)],
            ["Toplam soru", data.total],
            ["Doğru", data.correct],
            ["Yanlış", data.wrong],
            ["Geçersiz yanıt", data.invalid],
            ["Geçersiz yanıt oranı", percent(data.invalid_rate)],
            ["%95 güven aralığı", intervalText],
        ];

        for (const [label, value] of fields) {
            const card = document.createElement("div");
            card.className = "metric";
            if (label === "Doğruluk") card.classList.add("metric--accuracy");
            if (label === "Doğru") card.classList.add("metric--correct");
            if (label === "Yanlış") card.classList.add("metric--wrong");
            if (label === "Geçersiz yanıt") card.classList.add("metric--invalid");
            if (label === "%95 güven aralığı") card.classList.add("metric--interval");
            const term = document.createElement("dt");
            const description = document.createElement("dd");

            term.textContent = label;
            description.textContent = value;

            card.append(term, description);
            if (label === "Doğruluk") {
                const track = document.createElement("div");
                track.className = "accuracy-track";
                track.setAttribute("aria-hidden", "true");
                const fill = document.createElement("span");
                fill.style.width = `${Math.max(0, Math.min(100, data.accuracy * 100))}%`;
                track.appendChild(fill);
                card.appendChild(track);
            }
            summary.appendChild(card);
        }

        message.textContent =
            data.confidence_interval_note ?? "Sonuçlar yüklendi.";
        message.dataset.tone = data.confidence_interval_note ? "warning" : "neutral";
    } catch {
        if (section.dataset.runId === String(runId)) {
            message.dataset.tone = "error";
            message.textContent =
                "Sonuçlar yüklenemedi. Yeniden deneyin.";
        }
    }
}

function closeReport(restoreFocus = true) {
    const report = document.querySelector(".report-column");
    report.classList.remove("is-open");
    if (restoreFocus) {
        const selectedRow = document.querySelector("#runs-body tr.is-selected");
        selectedRow?.querySelector(".run-button").focus();
    }
}

document.getElementById("close-report").addEventListener("click", () => closeReport());
document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && window.matchMedia("(max-width: 760px)").matches) closeReport();
});
document.getElementById("refresh-runs").addEventListener("click", loadRuns);
document.getElementById("run-search").addEventListener("input", () => {
    activateTab("runs-tab");
    renderRuns();
});
for (const id of ["model-filter", "status-filter"]) {
    document.getElementById(id).addEventListener("change", renderRuns);
}
document.getElementById("comparison-benchmark").addEventListener("change", renderComparison);
const tabs = [...document.querySelectorAll('[role="tab"]')];
for (const tab of tabs) {
    tab.addEventListener("click", () => activateTab(tab.id));
    tab.addEventListener("keydown", (event) => {
        if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
        event.preventDefault();
        const index = tabs.indexOf(tab);
        const target = event.key === "Home" ? tabs[0] : event.key === "End" ? tabs[tabs.length - 1]
            : tabs[(index + (event.key === "ArrowRight" ? 1 : tabs.length - 1)) % tabs.length];
        activateTab(target.id);
        target.focus();
    });
}

for (const id of ["comparison-first", "comparison-second"]) {
    document.getElementById(id).addEventListener(
        "change",
        updateCompareButton
    );
}

document.getElementById("compare-runs").addEventListener(
    "click",
    compareSelectedRuns
);

loadRuns();
