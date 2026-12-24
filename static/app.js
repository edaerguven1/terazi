// Koşu oluşturmak ve kuyruğa almak ayrı kullanıcı işlemleridir.
const state = {
    runs: [],
    models: new Map(),
    modelRecords: new Map(),
    benchmarks: new Map(),
    progress: new Map(),
    summaries: new Map(),
    finalReport: null,
    finalRunIds: new Set(),
    creatingRun: false,
    enqueuingRunIds: new Set(),
};
const generationLabels = {
    "free-text-v1": "Serbest üretim",
    "grammar-choice-v1": "Seçenek harfiyle sınırlı üretim",
};
const statusLabels = {
    pending: "Bekliyor", queued: "Kuyrukta", running: "Çalışıyor",
    completed: "Tamamlandı", failed: "Başarısız",
};
const percent = (value) => (value * 100).toLocaleString("tr-TR", {
    maximumFractionDigits: 1,
}) + "%";
const durationText = (value) => {
    if (!Number.isFinite(value)) return "Kayıt yok";
    const totalSeconds = Math.max(0, Math.round(value));
    const hours = Math.floor(totalSeconds / 3600);
    const minutes = Math.floor((totalSeconds % 3600) / 60);
    const seconds = totalSeconds % 60;
    return [
        hours ? `${hours} sa` : "",
        minutes ? `${minutes} dk` : "",
        `${seconds} sn`,
    ].filter(Boolean).join(" ");
};

async function readJson(url) {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

async function postJson(url, body) {
    let response;
    try {
        response = await fetch(url, {
            method: "POST",
            ...(body === undefined ? {} : {
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(body),
            }),
        });
    } catch {
        throw new Error("İstek sonucu alınamadı. Yeniden göndermeden önce listeyi yenileyip durumu kontrol et.");
    }
    const data = await response.json().catch(() => null);
    if (!response.ok) {
        const detail = data?.detail;
        const message = typeof detail === "string" ? detail
            : Array.isArray(detail) ? detail.map((item) => item.msg).join(" · ")
            : `İşlem tamamlanamadı (HTTP ${response.status}).`;
        throw new Error(message);
    }
    return data;
}

function canUseModel(model) {
    if (model?.provider === "aigency") {
        return Number.isInteger(model.assistant_id) && model.assistant_id > 0;
    }
    if (!["llama_cpp", "evren"].includes(model?.provider)) return false;
    return typeof model.model_identifier === "string"
        && model.model_identifier.trim().length > 0
        && model.assistant_id == null
        && (model.provider !== "evren"
            || model.model_identifier.trim().toLowerCase() !== "auto");
}

function updateOverview() {
    for (const [id, count] of [
        ["total-runs", state.runs.length],
        ["completed-runs", state.runs.filter((run) => run.status === "completed").length],
        ["active-runs", state.runs.filter((run) => ["running", "queued"].includes(run.status)).length],
        ["failed-runs", state.runs.filter((run) => run.status === "failed").length],
    ]) document.getElementById(id).textContent = count;
    document.getElementById("run-count").textContent = state.runs.length;
    document.getElementById("final-run-count").textContent = state.finalRunIds.size || "—";
}

function rememberRun(run) {
    const index = state.runs.findIndex((item) => item.id === run.id);
    if (index < 0) state.runs.unshift(run);
    else state.runs[index] = run;
    updateOverview();
}

function updateCreateMethod() {
    const model = state.modelRecords.get(Number(document.getElementById("new-run-model").value));
    const method = document.getElementById("new-run-method");
    const grammar = method.querySelector('[value="grammar-choice-v1"]');
    grammar.disabled = model?.provider !== "llama_cpp";
    if (grammar.disabled && method.value === "grammar-choice-v1") method.value = "free-text-v1";
    method.disabled = !canUseModel(model);
    document.getElementById("create-run").disabled = state.creatingRun
        || !canUseModel(model)
        || !document.getElementById("new-run-benchmark").value;
    document.getElementById("new-run-method-note").textContent = !model
        ? "Önce bir model seç."
        : ["aigency", "evren"].includes(model.provider)
            ? "Bu bağlantıda serbest üretim destekleniyor."
            : method.value === "grammar-choice-v1"
                ? "Yanıt seçenek harfleriyle sınırlandırılır; serbest biçimde talimata uyumu ölçmez."
                : "Model yanıtı açıklama içerebilir. Seçenek harfiyle sınırlı üretimi de seçebilirsin.";
}

function populateCreateOptions() {
    const modelSelect = document.getElementById("new-run-model");
    fillSelect(modelSelect, [...state.modelRecords.values()].map((model) => [model.id, model.name]), "Bir model seç");
    for (const option of modelSelect.options) {
        if (!option.value) continue;
        option.disabled = !canUseModel(state.modelRecords.get(Number(option.value)));
        if (option.disabled) option.textContent += " — bağlantı bilgileri uygun değil";
    }
    fillSelect(document.getElementById("new-run-benchmark"), [...state.benchmarks], "Bir set seç");
    document.getElementById("new-run").disabled = false;
    updateCreateMethod();
}

function openNewRunDialog() {
    document.getElementById("new-run-form").reset();
    document.getElementById("new-run-message").hidden = true;
    populateCreateOptions();
    const message = document.getElementById("new-run-message");
    if (![...state.modelRecords.values()].some(canUseModel) || state.benchmarks.size === 0) {
        message.textContent = "Koşu oluşturmak için bağlantı bilgileri uygun bir model ve bir kıyaslama seti gerekli. Listeleri Yenile düğmesiyle tekrar yükleyebilirsin.";
        message.dataset.tone = "error";
        message.hidden = false;
    }
    document.documentElement.classList.add("dialog-open");
    document.getElementById("new-run-dialog").showModal();
}

async function createSelectedRun(event) {
    event.preventDefault();
    if (state.creatingRun) return;
    const modelId = Number(document.getElementById("new-run-model").value);
    const benchmarkId = Number(document.getElementById("new-run-benchmark").value);
    if (!canUseModel(state.modelRecords.get(modelId)) || !state.benchmarks.has(benchmarkId)) return;
    const method = document.getElementById("new-run-method").value;
    const message = document.getElementById("new-run-message");
    const button = document.getElementById("create-run");
    state.creatingRun = true;
    document.getElementById("new-run-fields").disabled = true;
    document.getElementById("new-run-form").setAttribute("aria-busy", "true");
    for (const id of ["create-run", "cancel-new-run", "close-new-run"]) document.getElementById(id).disabled = true;
    button.textContent = "Oluşturuluyor…";
    message.hidden = true;
    try {
        const created = await postJson("/runs", {
            model_id: modelId,
            benchmark_id: benchmarkId,
            generation_method: method,
        });
        if (!Number.isInteger(created?.id)) {
            throw new Error("Koşu yanıtı alınamadı. Yeniden oluşturmadan önce listeyi yenileyerek kontrol et.");
        }
        rememberRun(created);
        if (created.generation_method !== method) {
            throw new Error(`Koşu ${created.id} oluşturuldu, ancak seçilen yöntem doğrulanamadı. Terazi API'sini güncelle ve bu koşuyu kuyruğa alma.`);
        }
        for (const id of ["run-search", "model-filter", "status-filter"]) document.getElementById(id).value = "";
        document.getElementById("new-run-dialog").close();
        renderRuns();
        await loadRuns();
        await openRun(created.id);
    } catch (error) {
        message.textContent = error.message;
        message.dataset.tone = "error";
        message.hidden = false;
    } finally {
        state.creatingRun = false;
        document.getElementById("new-run-fields").disabled = false;
        document.getElementById("new-run-form").setAttribute("aria-busy", "false");
        for (const id of ["cancel-new-run", "close-new-run"]) document.getElementById(id).disabled = false;
        button.textContent = "Koşuyu oluştur";
        updateCreateMethod();
    }
}

async function enqueueSelectedRun() {
    const runId = Number(document.getElementById("run-results").dataset.runId);
    const run = state.runs.find((item) => item.id === runId);
    if (!run || run.status !== "pending" || state.enqueuingRunIds.has(runId)) return;
    state.enqueuingRunIds.add(runId);
    const button = document.getElementById("enqueue-run");
    button.disabled = true;
    button.textContent = "Kuyruğa alınıyor…";
    const isSelected = () => document.getElementById("run-results").dataset.runId === String(runId);
    try {
        const queued = await postJson(`/runs/${runId}/enqueue`);
        if (queued?.id !== runId) throw new Error("Kuyruk yanıtı doğrulanamadı. Durumu yenileyerek kontrol et.");
        rememberRun(queued);
        renderRuns();
        await loadRuns();
        if (isSelected()) await loadRunResults(runId);
    } catch (error) {
        if (isSelected()) {
            await loadRunResults(runId);
            if (isSelected()) {
                const message = document.getElementById("run-action-message");
                message.textContent = error.message;
                message.dataset.tone = "error";
                message.hidden = false;
            }
        }
    } finally {
        state.enqueuingRunIds.delete(runId);
        if (isSelected()) {
            button.disabled = false;
            button.textContent = "Kuyruğa al";
        }
    }
}

function makeCell(label) {
    const cell = document.createElement("td");
    cell.dataset.label = label;
    return cell;
}

function formatRunTiming(run) {
    if (!run.started_at) return ["Başlamadı", run.status === "queued" ? "Kuyrukta" : "—"];
    const started = new Date(run.started_at);
    if (Number.isNaN(started.getTime())) return ["Kayıt yok", "—"];
    const date = started.toLocaleString("tr-TR", {
        day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit",
    });
    const finished = run.finished_at ? new Date(run.finished_at) : null;
    const end = finished && !Number.isNaN(finished.getTime()) ? finished : new Date();
    const totalSeconds = Math.max(0, Math.round((end - started) / 1000));
    const minutes = Math.floor(totalSeconds / 60);
    const seconds = totalSeconds % 60;
    const duration = `${minutes.toLocaleString("tr-TR")} dk ${String(seconds).padStart(2, "0")} sn`;
    return [date, finished ? duration : `${duration} · sürüyor`];
}

function openRun(runId) {
    if (state.finalRunIds.has(runId)) {
        document.getElementById("scope-filter").value = "final";
    } else {
        document.getElementById("scope-filter").value = "history";
    }
    activateTab("runs-tab");
    renderRuns();
    return loadRunResults(runId);
}

function renderRuns() {
    const body = document.getElementById("runs-body");
    const search = document.getElementById("run-search").value.trim().toLocaleLowerCase("tr-TR");
    const modelId = document.getElementById("model-filter").value;
    const status = document.getElementById("status-filter").value;
    const scope = document.getElementById("scope-filter").value;
    const selectedId = document.getElementById("run-results").dataset.runId;
    const visible = state.runs.filter((run) => {
        const text = [run.id, `koşu ${run.id}`, state.models.get(run.model_id),
            state.benchmarks.get(run.benchmark_id), statusLabels[run.status]]
            .join(" ").toLocaleLowerCase("tr-TR");
        return (!modelId || String(run.model_id) === modelId)
            && (!status || run.status === status)
            && (!scope || (scope === "final") === state.finalRunIds.has(run.id))
            && (!search || text.includes(search));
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
        const timingCell = makeCell("Tarih & süre");
        timingCell.className = "timing-cell";
        const [startedLabel, durationLabel] = formatRunTiming(run);
        const started = document.createElement("span");
        started.textContent = startedLabel;
        const duration = document.createElement("small");
        duration.textContent = durationLabel;
        timingCell.append(started, duration);
        row.appendChild(timingCell);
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

function intervalText(interval) {
    return Array.isArray(interval) && interval.length === 2
        ? `${percent(interval[0])}–${percent(interval[1])}` : "Hesaplanamadı";
}

function intervalPlot(run) {
    const plot = document.createElement("span");
    plot.className = "matrix-interval";
    if (Array.isArray(run.confidence_interval) && run.confidence_interval.length === 2) {
        const [lower, upper] = run.confidence_interval;
        const band = document.createElement("i");
        band.style.left = `${Math.max(0, lower * 100)}%`;
        band.style.width = `${Math.max(1, (upper - lower) * 100)}%`;
        const point = document.createElement("b");
        point.style.left = `${Math.max(0, Math.min(100, run.accuracy * 100))}%`;
        plot.append(band, point);
    }
    return plot;
}

function renderWinners(report) {
    const container = document.getElementById("final-groups");
    container.replaceChildren();
    for (const group of report.groups) {
        const winners = group.runs.filter((run) => group.winner_run_ids.includes(run.run_id));
        const card = document.createElement("article");
        card.className = "winner-card";
        const icon = document.createElement("span");
        icon.className = "winner-icon";
        icon.textContent = "↗";
        const content = document.createElement("div");
        const eyebrow = document.createElement("p");
        eyebrow.className = "eyebrow";
        eyebrow.textContent = `${group.title.toLocaleUpperCase("tr-TR")} · EN YÜKSEK SKOR`;
        const title = document.createElement("h2");
        title.textContent = winners.map((run) => run.display_name).join(" / ") || "Henüz belirlenmedi";
        const detail = document.createElement("p");
        detail.textContent = winners.length
            ? `${percent(winners[0].accuracy)} doğruluk · %95 GA ${intervalText(winners[0].confidence_interval)}`
            : "Final kapsamı tamamlanmadı.";
        content.append(eyebrow, title, detail);
        const score = document.createElement("strong");
        score.textContent = winners.length ? percent(winners[0].accuracy) : "—";
        card.append(icon, content, score);
        container.appendChild(card);
    }
}

function renderMatrix(report) {
    const table = document.getElementById("final-matrix");
    table.replaceChildren();
    const providers = [...new Set(report.groups.flatMap(
        (group) => group.runs.map((run) => run.provider)
    ))];
    const head = document.createElement("thead");
    const headRow = document.createElement("tr");
    for (const label of ["Model", ...report.groups.map((group) => group.title)]) {
        const cell = document.createElement("th");
        cell.scope = "col";
        cell.textContent = label;
        headRow.appendChild(cell);
    }
    head.appendChild(headRow);
    table.appendChild(head);

    const body = document.createElement("tbody");
    for (const provider of providers) {
        const runs = report.groups.map((group) =>
            group.runs.find((run) => run.provider === provider) ?? null
        );
        const firstRun = runs.find(Boolean);
        const totals = runs.filter(Boolean).reduce((summary, run) => ({
            total: summary.total + run.total,
            extractable: summary.extractable + run.total - run.invalid,
            strict: summary.strict + run.strict_format_valid,
        }), { total: 0, extractable: 0, strict: 0 });
        const row = document.createElement("tr");
        const modelCell = document.createElement("th");
        modelCell.scope = "row";
        const modelName = document.createElement("strong");
        modelName.textContent = firstRun?.display_name ?? provider;
        const providerLabel = document.createElement("small");
        providerLabel.textContent = provider === "llama_cpp" ? "Yerel · Q4_K_M" : provider.toLocaleUpperCase("tr-TR");
        const coverageLabel = document.createElement("small");
        coverageLabel.className = "model-coverage";
        coverageLabel.textContent = totals.total
            ? `Seçim ${percent(totals.extractable / totals.total)} · katı biçim ${percent(totals.strict / totals.total)}`
            : "Ölçüm bulunamadı";
        modelCell.append(modelName, providerLabel, coverageLabel);
        row.appendChild(modelCell);

        for (const [index, run] of runs.entries()) {
            const cell = document.createElement("td");
            if (!run) {
                cell.textContent = "—";
                row.appendChild(cell);
                continue;
            }
            if (report.groups[index].winner_run_ids.includes(run.run_id)) cell.classList.add("is-best");
            const button = document.createElement("button");
            button.type = "button";
            button.className = "matrix-score";
            button.textContent = percent(run.accuracy);
            button.addEventListener("click", () => openRun(run.run_id));
            const ci = document.createElement("small");
            ci.textContent = `%95 GA ${intervalText(run.confidence_interval)} · ${run.correct}/${run.total} doğru`;
            cell.append(button, ci, intervalPlot(run));
            row.appendChild(cell);
        }

        body.appendChild(row);
    }
    table.appendChild(body);
}

function renderFinalAnalysis(report) {
    const grid = document.getElementById("final-analysis-grid");
    grid.replaceChildren();
    for (const group of report.groups) {
        const section = document.createElement("article");
        section.className = "analysis-group";
        const title = document.createElement("h3");
        title.textContent = group.title;
        section.appendChild(title);
        for (const comparison of group.comparisons) {
            const first = group.runs.find((run) => run.run_id === comparison.first_run_id);
            const second = group.runs.find((run) => run.run_id === comparison.second_run_id);
            if (!first || !second) continue;
            const [lower, upper] = comparison.difference_confidence_interval;
            const difference = comparison.accuracy_difference * 100;
            let verdict = "Fark net değil";
            let tone = "uncertain";
            if (lower > 0) {
                verdict = `Bu örneklemde ${second.display_name} önde`;
                tone = "clear";
            } else if (upper < 0) {
                verdict = `Bu örneklemde ${first.display_name} önde`;
                tone = "clear";
            }
            const card = document.createElement("div");
            card.className = "analysis-pair";
            card.dataset.tone = tone;
            const names = document.createElement("strong");
            names.textContent = `${first.display_name} ↔ ${second.display_name}`;
            const result = document.createElement("span");
            result.textContent = verdict;
            const detail = document.createElement("small");
            const observedLeader = difference > 0 ? second : difference < 0 ? first : null;
            const leaderDifference = Math.abs(difference);
            const leaderInterval = difference < 0
                ? [-upper * 100, -lower * 100] : [lower * 100, upper * 100];
            const points = (value) => value.toLocaleString("tr-TR", {
                maximumFractionDigits: 1, signDisplay: "exceptZero",
            });
            detail.textContent = observedLeader
                ? `Gözlenen fark: ${observedLeader.display_name} +${leaderDifference.toLocaleString("tr-TR", { maximumFractionDigits: 1 })} puan · ${observedLeader.display_name} lehine %95 aralık: ${points(leaderInterval[0])} ile ${points(leaderInterval[1])} puan`
                : `Gözlenen skorlar eşit · %95 fark aralığı: ${points(lower * 100)} ile ${points(upper * 100)} puan`;
            card.append(names, result, detail);
            section.appendChild(card);
        }
        grid.appendChild(section);
    }
}

function renderQuality(report) {
    const quality = report.data_quality;
    const grid = document.getElementById("final-quality-grid");
    grid.replaceChildren();
    const entries = [
        ["Tamamlanma", quality.recorded_answers, quality.expected_answers, "Kayıtlı / planlanan yanıt"],
        ["Seçim çıkarma", quality.selection_extractable_answers, quality.recorded_answers, "Açık seçim bulunabilen"],
        ["Tek-harf biçimi", quality.strict_format_valid_answers, quality.recorded_answers, "Yanıt biçimi göstergesi"],
        ["Sağlayıcı telemetrisi", quality.finish_reason_recorded_answers, quality.recorded_answers, `Token ve bitiş nedeni kapsamı · ${quality.truncated_answers} kesilmiş yanıt`],
    ];
    for (const [label, value, total, note] of entries) {
        const card = document.createElement("div");
        const heading = document.createElement("span");
        heading.textContent = label;
        const number = document.createElement("strong");
        number.textContent = `${value.toLocaleString("tr-TR")}/${total.toLocaleString("tr-TR")}`;
        const track = document.createElement("span");
        track.className = "quality-track";
        const fill = document.createElement("i");
        fill.style.width = `${total ? Math.min(100, value / total * 100) : 0}%`;
        track.appendChild(fill);
        const detail = document.createElement("small");
        detail.textContent = note;
        card.append(heading, number, track, detail);
        grid.appendChild(card);
    }
    const complete = report.complete && quality.recorded_answers === quality.expected_answers;
    const status = document.getElementById("quality-status");
    status.textContent = complete ? "Planlanan kapsam tamamlandı" : "Eksik kapsam";
    status.dataset.tone = complete ? "success" : "warning";
}

function renderMethodology(report) {
    const method = report.methodology;
    const list = document.getElementById("final-methodology-list");
    list.replaceChildren();
    for (const [term, value] of [
        ["Ana metrik", method.primary_metric],
        ["Yanıt üretimi", "Serbest üretim"],
        ["Seçim kuralı", "Yanıtın başındaki seçenek harfi"],
        ["Kesilmiş yanıt", "Boş değilse aynı kuralla puanlanır"],
        ["Bootstrap", `${method.bootstrap_repetitions.toLocaleString("tr-TR")} tekrar · tohum ${method.bootstrap_seed}`],
        ["Gruplama", `Belebele: ${method.reading_group} · TurkMorf: ${method.morphology_group}`],
    ]) {
        const wrapper = document.createElement("div");
        const dt = document.createElement("dt");
        const dd = document.createElement("dd");
        dt.textContent = term;
        dd.textContent = value;
        wrapper.append(dt, dd);
        list.appendChild(wrapper);
    }
}

function renderFinalReport() {
    const report = state.finalReport;
    const groups = document.getElementById("final-groups");
    groups.replaceChildren();
    if (!report) {
        const message = document.createElement("p");
        message.className = "final-empty";
        message.textContent = "Final sonuç özeti yüklenemedi. Koşu geçmişi sekmesinden kayıtlara erişebilirsin.";
        groups.appendChild(message);
        document.getElementById("final-status").textContent = "Yüklenemedi";
        document.getElementById("final-status").dataset.tone = "error";
        return;
    }

    document.getElementById("final-benchmark-total").textContent = report.totals.benchmarks;
    document.getElementById("final-run-total").textContent = report.totals.runs;
    document.getElementById("final-answer-total").textContent = report.totals.answers.toLocaleString("tr-TR");
    document.getElementById("final-status").textContent = report.complete ? "6/6 tamamlandı" : "Eksik ölçüm";
    document.getElementById("final-status").dataset.tone = report.complete ? "success" : "warning";
    document.getElementById("export-final-csv").disabled = !report.complete;
    renderWinners(report);
    renderMatrix(report);
    renderFinalAnalysis(report);
    renderQuality(report);
    renderMethodology(report);

    const credit = report.credit;
    document.getElementById("final-credit-used").textContent = credit
        ? credit.observed_used.toLocaleString("tr-TR") : "Bildirilmedi";
    document.getElementById("final-credit-remaining").textContent = credit
        ? credit.remaining_after_final.toLocaleString("tr-TR") : "Bildirilmedi";
    document.getElementById("final-credit-note").textContent = credit?.note
        ?? "Kredi kayıtları bulunamadı.";
    const notes = document.getElementById("final-notes-list");
    notes.replaceChildren();
    for (const value of report.notes ?? []) {
        const item = document.createElement("li");
        item.textContent = value;
        notes.appendChild(item);
    }
}

function exportFinalCsv() {
    const report = state.finalReport;
    if (!report?.complete) return;
    const percent = (value) => value == null ? "" : (value * 100).toFixed(2).replace(".", ",");
    const decimal = (value) => value == null ? "Bildirilmedi" : value.toFixed(2).replace(".", ",");
    const rows = [[
        "Kıyaslama seti", "Model", "Sağlayıcı", "Koşu kimliği", "Toplam soru",
        "Doğru seçim", "Yanlış seçim", "Seçim çıkarılamayan yanıt",
        "Seçim doğruluğu (%)", "%95 güven aralığı alt sınır (%)", "%95 güven aralığı üst sınır (%)",
        "Tek harf biçimine uyum (%)", "Ortalama kayıtlı çağrı süresi (saniye)",
        "Kapsam", "Üretim yöntemi", "Ayrıştırma kuralı", "Protokol", "Açıklama",
    ]];
    for (const group of report.groups) {
        for (const run of group.runs) {
            rows.push([
                group.title, run.display_name,
                run.provider === "llama_cpp" ? "Yerel llama.cpp" : run.provider.toUpperCase(),
                run.run_id, run.total, run.correct, run.wrong, run.invalid,
                percent(run.accuracy), percent(run.confidence_interval?.[0]), percent(run.confidence_interval?.[1]),
                percent(run.strict_format_valid_rate), decimal(run.resources.mean_latency_seconds),
                `${run.total} soruluk bütçeli altküme; tam kaynak ölçümü değil`,
                report.methodology.generation_method, report.methodology.parser_rule, report.protocol,
                `Doğruluk = doğru seçim / toplam soru. Çıkarılamayan seçimler sıfır puandır. Tek harf uyumu ayrı metriktir. Güven aralığı: gruplu bootstrap, ${report.methodology.bootstrap_repetitions} tekrar, seed ${report.methodology.bootstrap_seed}; genel model başarımı garantisi değildir.`,
            ]);
        }
    }
    const quote = (value) => `"${String(value).replaceAll('"', '""')}"`;
    const csv = rows.map((row) => row.map(quote).join(";")).join("\r\n");
    const url = URL.createObjectURL(new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }));
    const link = document.createElement("a");
    link.href = url;
    link.download = "terazi-final-sonuclari.csv";
    link.click();
    URL.revokeObjectURL(url);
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
        const [runs, models, benchmarks, finalReport] = await Promise.all([
            readJson("/runs"), readJson("/models").catch(() => []),
            readJson("/benchmarks").catch(() => []),
            readJson("/final-report").catch(() => null),
        ]);
        state.runs = runs;
        state.models = new Map(models.map((item) => [item.id, item.name]));
        state.modelRecords = new Map(models.map((item) => [item.id, item]));
        state.benchmarks = new Map(benchmarks.map((item) => [item.id, item.name]));
        state.finalReport = finalReport;
        state.finalRunIds = new Set(finalReport?.final_run_ids ?? []);
        populateCreateOptions();
        state.progress.clear();
        state.summaries.clear();
        fillSelect(document.getElementById("model-filter"),
            [...new Set(runs.map((run) => run.model_id))].map((id) => [id, state.models.get(id) ?? `Model ${id}`]), "Tüm modeller");
        fillSelect(document.getElementById("comparison-benchmark"),
            [...new Set(runs.filter((run) => run.status === "completed").map((run) => run.benchmark_id))]
                .map((id) => [id, state.benchmarks.get(id) ?? `Set ${id}`]), "Bir kıyaslama seti seç");
        updateOverview();
        renderFinalReport();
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
        document.getElementById("new-run").disabled = false;
    }
}

// Aynı set için farklı model kaydı yoksa karşılaştırma sonucu üretmeyiz.
function renderComparison() {
    const benchmarkId =
        document.getElementById("comparison-benchmark").value;
    const message = document.getElementById("comparison-message");

    const finalGroup = state.finalReport?.groups.find(
        (group) => String(group.benchmark_id) === benchmarkId
    );
    const allowedFinalIds = new Set(finalGroup?.runs.map((run) => run.run_id) ?? []);
    const runs = state.runs.filter(
        (run) =>
            run.status === "completed" &&
            String(run.benchmark_id) === benchmarkId &&
            (!finalGroup || allowedFinalIds.has(run.id))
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
        [
            "Seçimi çıkarılamayan",
            `${first.invalid}/${first.total} (${percent(first.invalid_rate)})`,
            `${second.invalid}/${second.total} (${percent(second.invalid_rate)})`,
        ],
        ["Doğruluk", percent(first.accuracy), percent(second.accuracy)],
        [
            "Tek-harf biçimi",
            percent(first.strict_format_valid_rate),
            percent(second.strict_format_valid_rate),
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
    const pairedDifference = renderPairedDifference(data);
    if (pairedDifference) results.appendChild(pairedDifference);
    for (const note of data.comparison_notes ?? []) {
        const paragraph = document.createElement("p");
        paragraph.className = "comparison-footnote";
        paragraph.textContent = note;
        results.appendChild(paragraph);
    }
}

function renderPairedDifference(data) {
    const interval = data.difference_confidence_interval;
    if (data.difference_direction !== "second_minus_first"
        || !Number.isFinite(data.accuracy_difference)
        || !Array.isArray(interval) || interval.length !== 2
        || !interval.every(Number.isFinite)
        || interval[0] > interval[1]
        || !Number.isInteger(data.paired_group_count) || data.paired_group_count < 2) {
        return null;
    }

    const points = (value) => (value * 100).toLocaleString("tr-TR", {
        maximumFractionDigits: 1,
        signDisplay: "exceptZero",
    });
    const block = document.createElement("div");
    block.className = "comparison-message";
    const heading = document.createElement("strong");
    heading.textContent = "Eşli doğruluk farkı";
    const summary = document.createElement("p");
    const firstName = state.models.get(data.first.model_id) ?? `Koşu ${data.first.run_id}`;
    const secondName = state.models.get(data.second.model_id) ?? `Koşu ${data.second.run_id}`;
    const difference = data.accuracy_difference;
    const observedLeader = difference > 0 ? secondName : difference < 0 ? firstName : null;
    const leaderInterval = difference < 0 ? [-interval[1], -interval[0]] : interval;
    summary.textContent = observedLeader
        ? `Gözlenen fark: ${observedLeader} +${Math.abs(difference * 100).toLocaleString("tr-TR", { maximumFractionDigits: 1 })} puan. `
        + `${observedLeader} lehine %95 aralık: ${points(leaderInterval[0])} ile ${points(leaderInterval[1])} puan. `
        : `Gözlenen skorlar eşit. %95 fark aralığı: ${points(interval[0])} ile ${points(interval[1])} puan. `;
    summary.textContent += `${data.paired_group_count} ${data.settings?.bootstrap_grouping === "stem" ? "gövde" : "metin"} grubu.`;
    block.append(heading, summary);

    if (interval[0] === interval[1]) {
        const note = document.createElement("p");
        note.textContent = "Fark aralığı bu örneklemde tek değere daralmıştır; genel model farkı hakkında kesinlik göstermez.";
        block.appendChild(note);
    } else if (interval[0] <= 0 && interval[1] >= 0) {
        const note = document.createElement("p");
        note.textContent = "Aralık sıfırı içeriyor; fark bu örneklemde net değil. Bu, modellerin eşit olduğunu kanıtlamaz.";
        block.appendChild(note);
    }
    return block;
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
    const technicalDetails = document.getElementById("technical-details");
    const technicalSummary = document.getElementById("technical-summary");

    section.hidden = false;
    document.querySelector(".report-column").classList.add("is-open");
    section.dataset.runId = String(runId);
    title.textContent = `Koşu #${String(runId).padStart(2, "0")}`;
    message.textContent = "Sonuçlar yükleniyor...";
    message.dataset.tone = "neutral";
    summary.replaceChildren();
    technicalSummary.replaceChildren();
    technicalDetails.hidden = true;
    technicalDetails.open = false;
    document.getElementById("run-actions").hidden = true;
    document.getElementById("run-action-message").hidden = true;
    document.getElementById("run-method-label").hidden = true;
    for (const row of document.querySelectorAll("#runs-body tr")) {
        const selected = row.dataset.runId === String(runId);
        row.classList.toggle("is-selected", selected);
        row.querySelector(".run-button").setAttribute("aria-pressed", String(selected));
    }
    if (window.matchMedia("(max-width: 760px)").matches) {
        document.getElementById("close-report").focus();
    }

    try {
        const run = await readJson(`/runs/${runId}`);
        if (section.dataset.runId !== String(runId)) return;
        rememberRun(run);
        renderRuns();
        const methodLabel = document.getElementById("run-method-label");
        methodLabel.textContent = `Yöntem: ${generationLabels[run.generation_method] ?? "Kayıtlı değil"}`;
        methodLabel.hidden = false;

        if (run.status !== "completed") {
            const progress = await readJson(`/runs/${runId}/progress`).catch(() => null);
            if (section.dataset.runId !== String(runId)) return;
            if (progress) state.progress.set(runId, progress);
            renderRuns();
            message.textContent = run.status === "pending"
                ? "Koşu oluşturuldu. Sorular henüz modele gönderilmedi."
                : run.status === "queued"
                    ? "Koşu kuyrukta. Uygun worker çalıştığında işlenecek. İlerlemeyi Yenile düğmesiyle takip edebilirsin."
                    : run.status === "running"
                        ? `Koşu çalışıyor.${progress ? ` ${progress.answered_questions}/${progress.total_questions} soru cevaplandı.` : ""} İlerlemeyi Yenile düğmesiyle takip edebilirsin.`
                        : "Koşu tamamlanamadı. Kayıtları ve hata nedenini incele.";
            message.dataset.tone = run.status === "failed" ? "error" : "neutral";
            document.getElementById("run-actions").hidden = run.status !== "pending";
            document.getElementById("enqueue-run").disabled = state.enqueuingRunIds.has(runId);
            document.getElementById("enqueue-run").textContent = state.enqueuingRunIds.has(runId)
                ? "Kuyruğa alınıyor…" : "Kuyruğa al";
            return;
        }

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

        const resources = await readJson(`/runs/${runId}/resources`).catch(() => null);
        if (section.dataset.runId !== String(runId)) return;
        const seconds = (value) =>
            value.toLocaleString("tr-TR", { maximumFractionDigits: 2 }) + " sn";
        const tokens = (value) => value.toLocaleString("tr-TR");
        const fields = [
            ["Doğruluk", percent(data.accuracy)],
            ["Toplam soru", data.total],
            ["Doğru", data.correct],
            ["Yanlış", data.wrong],
            ["Seçimi çıkarılamayan", `${data.invalid}/${data.total} (${percent(data.invalid_rate)})`],
            ["%95 güven aralığı", intervalText],
        ];

        const technicalFields = [
            ["Yanıt biçimi", `${data.strict_format_valid}/${data.total} katı tek-harf (${percent(data.strict_format_valid_rate)})`],
        ];

        if (Number.isFinite(resources?.run_duration_seconds)) {
            fields.push(["Koşu süresi", durationText(resources.run_duration_seconds)]);
        }
        if (Number.isFinite(resources?.mean_latency_seconds)) {
            fields.push(["Ortalama yanıt süresi", seconds(resources.mean_latency_seconds)]);
        }
        for (const [label, value] of [
            ["Girdi token", resources?.prompt_tokens],
            ["Çıktı token", resources?.completion_tokens],
            ["Toplam token", resources?.total_tokens],
        ]) {
            if (Number.isInteger(value)) technicalFields.push([label, tokens(value)]);
        }
        if (resources?.finish_reason_recorded_answers > 0) {
            technicalFields.push([
                "Token sınırında kesilen",
                `${resources.truncated_answers}/${resources.finish_reason_recorded_answers} bildirilen yanıt`,
            ]);
        }

        const coverage = [];
        if (resources?.latency_measured_answers < resources?.recorded_answers) {
            coverage.push(resources.latency_measured_answers === 0
                ? "Yanıt süresi bildirilmedi"
                : `Yanıt süresi ${resources.latency_measured_answers}/${resources.recorded_answers} cevapta var`);
        }
        if (resources?.token_reported_answers < resources?.recorded_answers) {
            coverage.push(resources.token_reported_answers === 0
                ? "Token kullanımı sağlayıcı tarafından bildirilmedi"
                : `Token kullanımı ${resources.token_reported_answers}/${resources.recorded_answers} cevapta var`);
        }
        if (resources?.finish_reason_recorded_answers < resources?.recorded_answers) {
            coverage.push(resources.finish_reason_recorded_answers === 0
                ? "Bitiş nedeni sağlayıcı tarafından bildirilmedi"
                : `Bitiş nedeni ${resources.finish_reason_recorded_answers}/${resources.recorded_answers} cevapta var`);
        }
        if (coverage.length) {
            technicalFields.push([
                "Sağlayıcı telemetrisi",
                coverage.join(" · "),
            ]);
        }

        for (const [label, value] of fields) {
            const card = document.createElement("div");
            card.className = "metric";
            if (label === "Doğruluk") card.classList.add("metric--accuracy");
            if (label === "Doğru") card.classList.add("metric--correct");
            if (label === "Yanlış") card.classList.add("metric--wrong");
            if (label === "Seçimi çıkarılamayan") card.classList.add("metric--invalid");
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

        for (const [label, value] of technicalFields) {
            const wrapper = document.createElement("div");
            const term = document.createElement("dt");
            const description = document.createElement("dd");
            term.textContent = label;
            description.textContent = value;
            wrapper.append(term, description);
            technicalSummary.appendChild(wrapper);
        }
        technicalDetails.hidden = technicalFields.length === 0;

        message.textContent =
            data.confidence_interval_note ?? "Sonuçlar yüklendi.";
        message.dataset.tone = data.confidence_interval_note ? "warning" : "neutral";
        if (data.confidence_interval?.[0] === data.confidence_interval?.[1]
            && data.confidence_interval != null) {
            message.textContent += " Bootstrap aralığı bu örneklemde tek değere daralmıştır; genel model başarımı hakkında kesinlik göstermez.";
            message.dataset.tone = "warning";
        }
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
document.getElementById("export-final-csv").addEventListener("click", exportFinalCsv);
document.getElementById("open-pairwise-analysis").addEventListener("click", () => {
    const benchmark = document.getElementById("comparison-benchmark");
    if (!benchmark.value && benchmark.options.length > 1) benchmark.selectedIndex = 1;
    activateTab("comparison-tab");
    renderComparison();
});
document.addEventListener("keydown", (event) => {
    if (document.getElementById("new-run-dialog").open) return;
    if (event.key === "Escape" && window.matchMedia("(max-width: 760px)").matches) closeReport();
});
document.getElementById("refresh-runs").addEventListener("click", async () => {
    await loadRuns();
    const runId = Number(document.getElementById("run-results").dataset.runId);
    if (runId && document.querySelector(".report-column").classList.contains("is-open")) {
        await loadRunResults(runId);
    }
});

document.getElementById("new-run").addEventListener("click", openNewRunDialog);
document.getElementById("new-run-form").addEventListener("submit", createSelectedRun);
for (const id of ["new-run-model", "new-run-benchmark", "new-run-method"]) {
    document.getElementById(id).addEventListener("change", updateCreateMethod);
}
for (const id of ["cancel-new-run", "close-new-run"]) {
    document.getElementById(id).addEventListener("click", () => {
        if (!state.creatingRun) document.getElementById("new-run-dialog").close();
    });
}
document.getElementById("new-run-dialog").addEventListener("cancel", (event) => {
    if (state.creatingRun) event.preventDefault();
});
document.getElementById("new-run-dialog").addEventListener("close", () => {
    document.documentElement.classList.remove("dialog-open");
});
document.getElementById("enqueue-run").addEventListener("click", enqueueSelectedRun);
document.getElementById("run-search").addEventListener("input", () => {
    activateTab("runs-tab");
    renderRuns();
});
for (const id of ["scope-filter", "model-filter", "status-filter"]) {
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
