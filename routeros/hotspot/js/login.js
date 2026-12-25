"use strict";

const form = document.forms.login;
const button = document.getElementById("connect");
const notice = document.getElementById("security-notice");

function secureLogin() {
    try {
        const action = form.getAttribute("action");

        if (!action || action.includes("$(")) {
            return false;
        }

        const target = new URL(action, window.location.href);

        return window.location.protocol === "https:" &&
            target.protocol === "https:" &&
            target.origin === window.location.origin;
    } catch {
        return false;
    }
}

button.disabled = !secureLogin();

if (secureLogin()) {
    notice.textContent = "Secure HTTPS connection.";
} else {
    notice.textContent = "Open the trusted HTTPS login page to continue.";
}

form.addEventListener("submit", function (event) {
    if (!secureLogin()) {
        event.preventDefault();
        button.disabled = true;
    }
});
