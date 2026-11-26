/*
 * MediVoice front-end behaviour
 * -----------------------------
 * 1. New-consultation form: tab switching, drag & drop, client-side
 *    validation (type / size / duration), in-browser recording with the
 *    MediaRecorder API, upload with a progress bar (XMLHttpRequest).
 * 2. Pipeline tracker: polls /api/consultations/<id>/status every 2 s and
 *    updates the four stage cards; reloads the page when processing ends.
 * 3. Small helpers: confirmation dialogs, print button.
 *
 * All code is in this external file because the Content-Security-Policy
 * forbids inline scripts (a defence against cross-site scripting).
 */
(function () {
  "use strict";

  // ------------------------------------------------------------------ helpers
  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function showError(msg) {
    var box = $("#formError");
    if (!box) { alert(msg); return; }
    box.textContent = msg;
    box.classList.toggle("d-none", !msg);
  }

  /** Read the duration of an audio file in the browser (resolves null if unknown). */
  function audioDuration(file) {
    return new Promise(function (resolve) {
      var audio = document.createElement("audio");
      var url = URL.createObjectURL(file);
      audio.preload = "metadata";
      audio.onloadedmetadata = function () { URL.revokeObjectURL(url); resolve(isFinite(audio.duration) ? audio.duration : null); };
      audio.onerror = function () { URL.revokeObjectURL(url); resolve(null); };
      audio.src = url;
    });
  }

  // ------------------------------------------------------- consultation form
  var form = $("#consultationForm");
  if (form) {
    var maxBytes = parseInt(form.dataset.maxMb, 10) * 1024 * 1024;
    var maxSeconds = parseInt(form.dataset.maxMinutes, 10) * 60;
    var allowed = form.dataset.allowed.split(",");
    var fileInput = $("#audioFile");
    var modeInput = $("#mode");
    var activeMode = "audio";
    var recordedBlob = null;

    $all("[data-mode]").forEach(function (btn) {
      btn.addEventListener("click", function () { activeMode = btn.dataset.mode; showError(""); });
    });

    function setFileLabel(file) {
      $("#fileLabel").textContent = file ? file.name + " (" + (file.size / 1048576).toFixed(2) + " MB)"
                                         : "Drop an audio file here or click to browse";
    }

    function validateFile(file) {
      var ext = (file.name.split(".").pop() || "").toLowerCase();
      if (allowed.indexOf(ext) < 0) { return "Unsupported file type ." + ext + ". Allowed: " + allowed.join(", "); }
      if (file.size === 0) { return "The selected file is empty."; }
      if (file.size > maxBytes) { return "File is larger than " + form.dataset.maxMb + " MB."; }
      return null;
    }

    fileInput.addEventListener("change", function () {
      var file = fileInput.files[0];
      setFileLabel(file);
      showError(file ? validateFile(file) || "" : "");
    });

    var zone = $("#dropzone");
    ["dragenter", "dragover"].forEach(function (ev) {
      zone.addEventListener(ev, function (e) { e.preventDefault(); zone.classList.add("mv-drag"); });
    });
    ["dragleave", "drop"].forEach(function (ev) {
      zone.addEventListener(ev, function (e) { e.preventDefault(); zone.classList.remove("mv-drag"); });
    });
    zone.addEventListener("drop", function (e) {
      if (e.dataTransfer.files.length) {
        fileInput.files = e.dataTransfer.files;
        fileInput.dispatchEvent(new Event("change"));
      }
    });

    // ----- in-browser recording (MediaRecorder API)
    var recorder = null, chunks = [], timer = null, started = 0;
    var recordBtn = $("#recordBtn");
    function fmt(s) { return String(Math.floor(s / 60)).padStart(2, "0") + ":" + String(Math.floor(s % 60)).padStart(2, "0"); }

    recordBtn.addEventListener("click", function () {
      if (recorder && recorder.state === "recording") { recorder.stop(); return; }
      if (!navigator.mediaDevices || !window.MediaRecorder) {
        showError("Recording is not supported in this browser. Please upload a file instead.");
        return;
      }
      navigator.mediaDevices.getUserMedia({ audio: true }).then(function (stream) {
        chunks = [];
        recorder = new MediaRecorder(stream);
        recorder.ondataavailable = function (e) { if (e.data.size) { chunks.push(e.data); } };
        recorder.onstop = function () {
          clearInterval(timer);
          stream.getTracks().forEach(function (t) { t.stop(); });
          recordedBlob = new Blob(chunks, { type: recorder.mimeType || "audio/webm" });
          var preview = $("#recordPreview");
          preview.src = URL.createObjectURL(recordedBlob);
          preview.classList.remove("d-none");
          recordBtn.classList.remove("mv-recording");
          $("#recordHint").textContent = "Recording ready. Click the button again to re-record.";
        };
        recorder.start(1000);
        started = Date.now();
        recordBtn.classList.add("mv-recording");
        $("#recordHint").textContent = "Recording... click again to stop.";
        timer = setInterval(function () {
          var secs = (Date.now() - started) / 1000;
          $("#recordTimer").textContent = fmt(secs);
          if (secs >= maxSeconds) { recorder.stop(); }
        }, 500);
      }).catch(function () { showError("Microphone access was denied."); });
    });

    // ----- submission with progress bar
    form.addEventListener("submit", function (e) {
      e.preventDefault();
      showError("");
      var data = new FormData(form);
      data.delete("audio_file");
      var file = null;

      if (activeMode === "text") {
        var text = $("#consultationText").value.trim();
        if (text.length < 20) { showError("Please type at least 20 characters of consultation text."); return; }
        modeInput.value = "text";
        data.set("mode", "text");
        send(data);
        return;
      }
      data.set("mode", "audio");
      data.delete("consultation_text");
      if (activeMode === "record") {
        if (!recordedBlob) { showError("Please record the consultation first."); return; }
        var ext = (recordedBlob.type.indexOf("ogg") >= 0) ? "ogg" : (recordedBlob.type.indexOf("mp4") >= 0 ? "m4a" : "webm");
        file = new File([recordedBlob], "recording." + ext, { type: recordedBlob.type });
      } else {
        file = fileInput.files[0];
        if (!file) { showError("Please choose an audio file."); return; }
      }
      var problem = validateFile(file);
      if (problem) { showError(problem); return; }
      audioDuration(file).then(function (secs) {
        if (secs && secs > maxSeconds) { showError("Audio is longer than " + form.dataset.maxMinutes + " minutes."); return; }
        data.append("audio_file", file, file.name);
        send(data);
      });
    });

    function send(data) {
      var btn = $("#submitBtn"), bar = $("#uploadProgress"), fill = $(".progress-bar", bar);
      btn.disabled = true;
      bar.classList.remove("d-none");
      var xhr = new XMLHttpRequest();
      xhr.open("POST", form.action);
      xhr.setRequestHeader("Accept", "application/json");
      xhr.upload.onprogress = function (e) {
        if (e.lengthComputable) { fill.style.width = Math.round(e.loaded / e.total * 100) + "%"; }
      };
      xhr.onload = function () {
        var res = {};
        try { res = JSON.parse(xhr.responseText); } catch (err) { res = { error: "Unexpected server response (" + xhr.status + ")." }; }
        if (xhr.status === 200 && res.ok) { window.location = res.url; return; }
        btn.disabled = false; bar.classList.add("d-none"); fill.style.width = "0%";
        showError(res.error || "Upload failed.");
      };
      xhr.onerror = function () { btn.disabled = false; bar.classList.add("d-none"); showError("Network error during upload."); };
      xhr.send(data);
    }
  }

  // --------------------------------------------------------- pipeline tracker
  var tracker = $("#tracker");
  if (tracker && tracker.dataset.status !== "ERROR") {
    var labels = { waiting: "waiting", running: "in progress...", done: "done", skipped: "skipped", error: "failed" };
    var poll = function () {
      fetch(tracker.dataset.statusUrl, { headers: { Accept: "application/json" }, credentials: "same-origin" })
        .then(function (r) { return r.json(); })
        .then(function (s) {
          Object.keys(s.stages || {}).forEach(function (name) {
            var card = $('[data-stage="' + name + '"]', tracker);
            if (!card) { return; }
            var state = s.stages[name];
            card.className = "mv-stage mv-" + state;
            var t = s.timings && s.timings[name];
            $(".mv-stage-state", card).textContent = labels[state] + (t ? " (" + t + " s)" : "");
          });
          if (s.message) { $("#trackerMessage").textContent = s.message; }
          if (s.status === "COMPLETED" || s.status === "ERROR") { window.location.reload(); return; }
          setTimeout(poll, 2000);
        })
        .catch(function () { setTimeout(poll, 5000); });
    };
    poll();
  }

  // ------------------------------------------------------------ misc helpers
  $all("form.mv-confirm").forEach(function (f) {
    f.addEventListener("submit", function (e) { if (!window.confirm(f.dataset.confirm)) { e.preventDefault(); } });
  });
  var printBtn = $("#printNow");
  if (printBtn) { printBtn.addEventListener("click", function () { window.print(); }); }
})();
