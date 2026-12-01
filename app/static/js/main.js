const form = document.getElementById("chat-form");
const input = document.getElementById("message-input");
const messages = document.getElementById("messages");
const sendButton = document.getElementById("send-button");
const newChatButton = document.getElementById("new-chat");
const sourcesElement = document.getElementById("sources");
const suggestionsElement = document.getElementById("suggestions");
const WELCOME_MESSAGE =
    "Welcome to Gadget Shop BD! \n" +
    "Ask me about our returns, exchanges and warranty policies.";

let isSending = false;


async function initializeSession() {

    const response = await fetch("/api/session", {
        method: "POST",
        credentials: "same-origin"
    });

    if (!response.ok) {
        throw new Error("Unable to initialize session.");
    }

    return response.json();
}


// Bot rows get an avatar image; user rows are just the bubble.
// Returns the message bubble, so the rest of the logic is unchanged.
function createMessage(role, text = "") {

    const row = document.createElement("div");
    row.className = `row ${role}`;

    if (role === "bot") {

        const avatar = document.createElement("div");
        avatar.className = "avatar bot-avatar";
        avatar.setAttribute("aria-hidden", "true");

        const icon = document.createElement("img");
        icon.src = "/static/assets/bot-avatar.svg";
        icon.alt = "";

        avatar.appendChild(icon);
        row.appendChild(avatar);
    }

    const element = document.createElement("div");
    element.className = `message ${role}`;
    element.textContent = text;

    row.appendChild(element);
    messages.appendChild(row);

    messages.scrollTop = messages.scrollHeight;

    return element;
}


function showWelcome() {

    createMessage("bot", WELCOME_MESSAGE);
}


function showTyping(bubble) {

    bubble.classList.add("typing");
    bubble.innerHTML = "<span></span><span></span><span></span>";
}


function hideTyping(bubble) {

    bubble.classList.remove("typing");
    bubble.textContent = "";
}


function setSending(value) {

    isSending = value;

    sendButton.disabled = value;

    input.disabled = value;

    sendButton.querySelector(".send-label").textContent = value
        ? "Sending..."
        : "Send";
}


function displaySources(sources) {

    sourcesElement.replaceChildren();

    if (!sources.length) return;

    const heading = document.createElement("strong");

    heading.textContent = "Reference documents";

    sourcesElement.appendChild(heading);

    sources.forEach(source => {

        const item = document.createElement("div");

        item.className = "source-item";

        item.textContent =
            `${source.document} — ${source.section || ""} ` +
            `(Pages: ${(source.pages || []).join(", ")})`;

        sourcesElement.appendChild(item);
    });
}


async function processSSE(response, assistantBubble) {

    const reader = response.body.getReader();

    const decoder = new TextDecoder();

    let buffer = "";

    let finished = false;

    async function processFrame(frame) {

        let eventName = "message";

        const dataLines = [];

        for (const line of frame.split(/\r?\n/)) {

            if (line.startsWith("event:")) {

                eventName = line.slice(6).trim();

            } else if (line.startsWith("data:")) {

                dataLines.push(
                    line.slice(5).trimStart()
                );
            }
        }

        if (!dataLines.length) return;

        const data = JSON.parse(
            dataLines.join("\n")
        );

        if (eventName === "delta") {

            // Keep the three dots until the first text actually arrives.
            if (assistantBubble.classList.contains("typing")) {

                hideTyping(assistantBubble);
            }

            assistantBubble.textContent += data.text;

            messages.scrollTop = messages.scrollHeight;
        }

        // if (eventName === "sources") {
        //     displaySources(data);
        // }

        if (eventName === "done") {

            finished = true;
        }

        if (eventName === "error") {

            throw new Error(
                data.message || "Chat response failed."
            );
        }
    }

    while (true) {

        const { value, done } = await reader.read();

        if (done) break;

        buffer += decoder.decode(
            value,
            { stream: true }
        );

        buffer = buffer.replace(/\r\n/g, "\n");

        let boundary;

        while (
            (boundary = buffer.indexOf("\n\n")) !== -1
        ) {

            const frame = buffer.slice(0, boundary);

            buffer = buffer.slice(boundary + 2);

            await processFrame(frame);
        }
    }

    if (buffer.trim()) {

        await processFrame(buffer);
    }

    if (!finished) {

        throw new Error(
            "The response stream ended unexpectedly."
        );
    }
}


async function sendMessage(message) {

    if (!message || isSending) return;

    setSending(true);

    sourcesElement.replaceChildren();

    suggestionsElement.classList.add("hidden");

    createMessage("user", message);

    const assistantBubble = createMessage("bot");

    showTyping(assistantBubble);

    const request = () => fetch(
        "/api/chat/stream",
        {
            method: "POST",
            credentials: "same-origin",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ message })
        }
    );

    try {

        let response = await request();

        // Refresh session if it expired.
        if (response.status === 401) {

            await initializeSession();

            response = await request();
        }

        if (!response.ok) {

            const body = await response.json().catch(
                () => ({})
            );

            throw new Error(
                body.detail || "Request failed."
            );
        }

        // Dots stay visible; processSSE removes them on the first delta.
        await processSSE(
            response,
            assistantBubble
        );

    } catch (error) {

        assistantBubble.className = "message error";

        assistantBubble.textContent = error.message;

    } finally {

        setSending(false);

        input.focus();
    }
}


form.addEventListener("submit", async event => {

    event.preventDefault();

    const message = input.value.trim();

    if (!message) return;

    input.value = "";

    await sendMessage(message);
});


suggestionsElement.addEventListener("click", event => {

    const chip = event.target.closest(".chip");

    if (!chip || isSending) return;

    sendMessage(chip.dataset.prompt);
});


newChatButton.addEventListener("click", async () => {

    if (isSending) return;

    try {

        const response = await fetch(
            "/api/chat/reset",
            {
                method: "DELETE",
                credentials: "same-origin"
            }
        );

        if (!response.ok) {

            throw new Error("Unable to reset conversation.");
        }

        messages.replaceChildren();

        sourcesElement.replaceChildren();

        suggestionsElement.classList.remove("hidden");

        showWelcome();

    } catch (error) {

        alert(error.message);
    }
});


showWelcome();

initializeSession().catch(console.error);