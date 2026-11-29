/* Choose a new password from a reset link. The token travels in the URL fragment, so it never reaches server logs. */
(function () {
  "use strict";
  const { api } = window.MM;
  const $ = (id) => document.getElementById(id);
  const token = decodeURIComponent(location.hash.slice(1));
  history.replaceState(null, "", "/reset");

  function bad(msg) { $("rs-loading").hidden = true; $("rs-bad").hidden = false; $("rs-bad").textContent = msg; }

  (async function () {
    if (!token) return bad("This reset link is incomplete. Open the full link you were sent.");
    try {
      const info = await api("GET", "/api/auth/password/reset/lookup?token=" + encodeURIComponent(token));
      $("rs-loading").hidden = true; $("reset-form").hidden = false;
      $("rs-email").textContent = info.email;
    } catch (e) { bad(e.message); }
  })();

  $("reset-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    $("rs-err").textContent = "";
    try {
      await api("POST", "/api/auth/password/reset", { token, password: $("rs-password").value });
      location.href = "/family";
    } catch (e) { $("rs-err").textContent = e.message; }
  });
})();
