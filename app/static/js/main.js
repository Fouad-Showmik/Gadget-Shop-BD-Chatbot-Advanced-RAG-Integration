const form = document.getElementById("chat-form");

const input = document.getElementById("message-input");

const messages = document.getElementById("messages");

const sendButton = document.getElementById("send-button");

const newChatButton = document.getElementById("new-chat");

const sourcesElement = document.getElementById("sources");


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


function createMessage(role, text = "") {

    const element = document.createElement("div");

    element.className = `message ${role}`;

    element.textContent = text;

    messages.appendChild(element);

    messages.scrollTop = messages.scrollHeight;

    return element;
}


function setSending(value) {

    isSending = value;

    sendButton.disabled = value;

    input.disabled = value;

    sendButton.textContent = value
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

            const frame = buffer.slice(
                0,
                boundary
            );

            buffer = buffer.slice(
                boundary + 2
            );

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

    createMessage("user", message);

    const assistantBubble = createMessage(
        "bot",
        "Thinking..."
    );

    try {

        let response = await fetch(
            "/api/chat/stream",
            {
                method: "POST",

                credentials: "same-origin",

                headers: {
                    "Content-Type": "application/json"
                },

                body: JSON.stringify({
                    message
                })
            }
        );

        // Refresh session if it expired.
        if (response.status === 401) {

            await initializeSession();

            response = await fetch(
                "/api/chat/stream",
                {
                    method: "POST",

                    credentials: "same-origin",

                    headers: {
                        "Content-Type": "application/json"
                    },

                    body: JSON.stringify({
                        message
                    })
                }
            );
        }

        if (!response.ok) {

            const body = await response.json().catch(
                () => ({})
            );

            throw new Error(
                body.detail || "Request failed."
            );
        }

        assistantBubble.textContent = "";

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

        createMessage(
            "bot",
            "Welcome back! What would you like to know?"
        );

    } catch (error) {

        alert(error.message);
    }
});


initializeSession().catch(console.error);