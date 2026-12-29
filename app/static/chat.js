
"use strict";

const elements = {
    messages: document.getElementById("messages"),
    form: document.getElementById("chat-form"),
    input: document.getElementById("message-input"),
    send: document.getElementById("send-button"),
    newChat: document.getElementById("new-chat"),
    thread: document.getElementById("thread-id"),
    loading: document.getElementById("loading"),
    error: document.getElementById("error-banner"),
    approval: document.getElementById("approval-panel"),
    approvalTool: document.getElementById("approval-tool"),
    approvalArgs: document.getElementById("approval-arguments"),
    approve: document.getElementById("approve-button"),
    reject: document.getElementById("reject-button"),
    statusDot: document.getElementById("status-dot"),
    connection: document.getElementById("connection-text"),
    quickActions: document.querySelectorAll(".quick-action")
};

let threadId = "";
let pendingAction = null;
let busy = false;
let online = false;
let uncertain = false;


function createThreadId() {
    return "web-" + crypto.randomUUID();
}


function scrollToBottom() {
    elements.messages.scrollTop =
        elements.messages.scrollHeight;
}


function addMessage(role, text, metadata = null) {
    const wrapper = document.createElement("article");

    wrapper.className = "message " + role;

    const label = document.createElement("div");
    label.className = "message-label";
    label.textContent =
        role === "user" ? "You" : "PG-02 Assistant";

    const bubble = document.createElement("div");
    bubble.className = "message-bubble";
    bubble.textContent = String(text);

    wrapper.append(label, bubble);

    if (metadata) {
        const details = document.createElement("div");
        details.className = "message-meta";

        const parts = [];

        if (metadata.status) {
            parts.push(
                "Status: " +
                metadata.status.replaceAll("_", " ")
            );
        }

        if (metadata.intent) {
            parts.push(
                "Intent: " +
                metadata.intent.replaceAll("_", " ")
            );
        }

        if (metadata.tenant_id) {
            parts.push("Tenant: " + metadata.tenant_id);
        }

        if (
            Array.isArray(metadata.tools_used) &&
            metadata.tools_used.length
        ) {
            parts.push(
                "Tools: " + metadata.tools_used.join(", ")
            );
        }

        if (metadata.next_action) {
            parts.push(
                "Next: " + metadata.next_action
            );
        }

        details.textContent = parts.join(" | ");
        wrapper.appendChild(details);
    }

    elements.messages.appendChild(wrapper);
    scrollToBottom();
}


function updateControls() {
    const chatBlocked =
        busy || Boolean(pendingAction) ||
        !online || uncertain;

    elements.input.disabled = chatBlocked;
    elements.send.disabled = chatBlocked;

    elements.newChat.disabled =
        busy || Boolean(pendingAction);

    elements.approve.disabled =
        busy || !pendingAction || !online || uncertain;

    elements.reject.disabled =
        busy || !pendingAction || !online || uncertain;

    elements.quickActions.forEach((button) => {
        button.disabled = chatBlocked;
    });

    elements.loading.hidden = !busy;
}


function setBusy(value) {
    busy = value;
    updateControls();
}


function showError(message) {
    elements.error.textContent = message;
    elements.error.hidden = false;
}


function clearError() {
    elements.error.textContent = "";
    elements.error.hidden = true;
}


function setConnection(value) {
    online = value;

    elements.statusDot.className =
        "status-dot " + (value ? "online" : "offline");

    elements.connection.textContent =
        value ? "API connected" : "API unavailable";

    updateControls();
}


async function checkHealth() {
    try {
        const response = await fetch("/health", {
            cache: "no-store"
        });

        const data = await response.json();

        setConnection(response.ok && data.ok === true);

    } catch {
        setConnection(false);
    }
}


function renderApproval() {
    if (!pendingAction) {
        elements.approval.hidden = true;
        elements.approvalTool.textContent = "";
        elements.approvalArgs.textContent = "";
        updateControls();
        return;
    }

    elements.approvalTool.textContent =
        "Action: " + pendingAction.name;

    elements.approvalArgs.textContent =
        JSON.stringify(pendingAction.args, null, 2);

    elements.approval.hidden = false;

    updateControls();
    scrollToBottom();
}


function extractError(data) {
    if (typeof data.detail === "string") {
        return data.detail;
    }

    if (Array.isArray(data.detail)) {
        return data.detail.map((item) => {
            return item.msg || "Invalid request.";
        }).join("; ");
    }

    return "The request could not be completed.";
}


async function postJSON(url, payload) {
    const response = await fetch(url, {
        method: "POST",
        headers: {
            "Content-Type": "application/json"
        },
        body: JSON.stringify(payload)
    });

    const data = await response.json();

    if (!response.ok) {
        const error = new Error(extractError(data));
        error.status = response.status;
        throw error;
    }

    return data;
}


function handleResponse(data) {
    if (
        !data ||
        !data.structured_response ||
        typeof data.structured_response.message !== "string"
    ) {
        throw new Error("Invalid response from the agent.");
    }

    const structured = data.structured_response;

    pendingAction = data.pending_action || null;

    addMessage(
        "assistant",
        structured.message,
        structured
    );

    renderApproval();
}


function handleRequestError(error) {
    if (error.status === 422) {
        showError(error.message);
        return;
    }

    // Do not automatically retry a request whose
    // execution outcome may be unknown.
    uncertain = true;
    pendingAction = null;

    renderApproval();

    showError(
        error.message +
        " The conversation state may have changed. " +
        "Start a new conversation instead of retrying " +
        "the same action."
    );
}


async function sendMessage(text) {
    if (busy || pendingAction || !online || uncertain) {
        return;
    }

    const message = text.trim();

    if (!message) {
        showError("Message cannot be empty.");
        return;
    }

    if (message.length > 4000) {
        showError("Message exceeds 4000 characters.");
        return;
    }

    clearError();
    setBusy(true);

    addMessage("user", message);
    elements.input.value = "";

    try {
        const data = await postJSON("/chat", {
            thread_id: threadId,
            message: message
        });

        handleResponse(data);

    } catch (error) {
        handleRequestError(error);

    } finally {
        setBusy(false);

        if (!elements.input.disabled) {
            elements.input.focus();
        }
    }
}


async function submitApproval(decision) {
    if (busy || !pendingAction || !online || uncertain) {
        return;
    }

    clearError();
    setBusy(true);

    try {
        const data = await postJSON("/approve", {
            thread_id: threadId,
            approve: decision,
            tool_call_id: pendingAction.id
        });

        addMessage(
            "user",
            decision
                ? "Approved the proposed action."
                : "Rejected the proposed action."
        );

        handleResponse(data);

    } catch (error) {
        handleRequestError(error);

    } finally {
        setBusy(false);
    }
}


function startNewConversation() {
    if (busy || pendingAction) {
        return;
    }

    threadId = createThreadId();

    pendingAction = null;
    uncertain = false;

    elements.thread.textContent = threadId;
    elements.messages.replaceChildren();
    elements.input.value = "";

    clearError();
    renderApproval();

    addMessage(
        "assistant",
        "Welcome to the PG-02 Tenant Onboarding Assistant.\n\n" +
        "I can help with KYC requirements, onboarding " +
        "policies, sample tenant records, payment status " +
        "and move-in information.\n\n" +
        "Sensitive operations require explicit human " +
        "approval. This channel uses demonstration data."
    );

    updateControls();

    if (online) {
        elements.input.focus();
    }
}


elements.form.addEventListener("submit", (event) => {
    event.preventDefault();
    sendMessage(elements.input.value);
});


elements.input.addEventListener("keydown", (event) => {
    if (
        event.key === "Enter" &&
        !event.shiftKey &&
        !event.isComposing
    ) {
        event.preventDefault();
        sendMessage(elements.input.value);
    }
});


elements.approve.addEventListener("click", () => {
    submitApproval(true);
});


elements.reject.addEventListener("click", () => {
    submitApproval(false);
});


elements.newChat.addEventListener("click", () => {
    startNewConversation();
});


elements.quickActions.forEach((button) => {
    button.addEventListener("click", () => {
        sendMessage(button.dataset.message);
    });
});


async function loadClientBranding() {
    try {
        const response = await fetch("/client", { cache: "no-store" });
        if (!response.ok) return;
        const client = await response.json();
        const badge = document.querySelector(".brand-icon");
        const title = document.querySelector(".brand h2");
        const subtitle = document.querySelector(".brand p");
        if (badge && client.brand_badge) badge.textContent = client.brand_badge;
        if (title && client.display_name) title.textContent = client.display_name;
        if (subtitle && client.city) subtitle.textContent = client.city + " Onboarding";
    } catch (_error) {
        // Keep static fallback branding when unavailable.
    }
}


startNewConversation();
loadClientBranding();
checkHealth();

setInterval(checkHealth, 15000);
