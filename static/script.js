const chatBox = document.getElementById("chat");
const messageInput = document.getElementById("message");
const fileForm = document.getElementById("fileForm");
const fileInput = document.getElementById("file");

let lastMessageCount = 0;

// ---------------- SEND TEXT ----------------
function sendMessage() {
  const msg = messageInput.value.trim();
  if (!msg) return;

  fetch("/send", {
    method: "POST",
    headers: {'Content-Type': 'application/x-www-form-urlencoded'},
    body: `room_id=${ROOM_ID}&message=${encodeURIComponent(msg)}`
  }).then(() => {
    messageInput.value = "";
  });
}

// ---------------- UPLOAD IMAGE ----------------
fileForm.addEventListener("submit", (e) => {
  e.preventDefault();
  const file = fileInput.files[0];
  if (!file) return;

  const formData = new FormData();
  formData.append("file", file);
  formData.append("room_id", ROOM_ID);

  fetch("/upload", {
    method: "POST",
    body: formData
  }).then(() => {
    fileInput.value = "";
  });
});

// ---------------- LOAD MESSAGES (SMART) ----------------
function loadMessages() {
  fetch(`/messages/${ROOM_ID}`)
    .then(res => res.json())
    .then(data => {

      // agar koi new message nahi → kuch mat karo
      if (data.length === lastMessageCount) return;

      // check: user bottom par hai ya nahi
      const isAtBottom =
        chatBox.scrollTop + chatBox.clientHeight >= chatBox.scrollHeight - 10;

      // sirf new messages add karo
      for (let i = lastMessageCount; i < data.length; i++) {
        const m = data[i];
        let div = document.createElement("div");

        if (m[1].startsWith("[FILE]")) {
          let file = m[1].replace("[FILE]", "").trim();
          div.className = "img-msg";
          div.innerHTML = `
            <b>${m[0]}</b><br>
            <a href="/image/${file}" target="_blank">
              <img src="/uploads/${file}">
            </a>
          `;
        } else {
          div.className = "text-msg";
          div.innerHTML = `<b>${m[0]}</b>: ${m[1]}`;
        }

        chatBox.appendChild(div);
      }

      lastMessageCount = data.length;

      // sirf tab auto-scroll jab user already bottom par ho
      if (isAtBottom) {
        chatBox.scrollTop = chatBox.scrollHeight;
      }
    });
}

// ---------------- POLLING ----------------
setInterval(loadMessages, 1200);
loadMessages();
