'use strict';
(async () => {
  const legacy = localStorage.getItem('currentHousehold');
  const fragment = location.hash.slice(1);
  if (fragment) history.replaceState(null, '', location.pathname);
  const credential = fragment || legacy;
  if (credential) {
    const response = await fetch('/api/session', {
      method: 'POST', headers: {Authorization: 'Bearer ' + credential}
    });
    if (!response.ok) throw Error('Reopen the private household link printed by the server.');
    const {household} = await response.json();
    // Move old offline queues, reports and diary preferences to a non-secret namespace.
    for (const key of Object.keys(localStorage)) {
      for (const base of ['groceries-v1-', 'diary-settings/']) {
        const prefix = base + credential;
        if (key.startsWith(prefix)) {
          const next = base + household + key.slice(prefix.length);
          if (localStorage.getItem(next) === null) localStorage.setItem(next, localStorage.getItem(key));
          localStorage.removeItem(key);
        }
      }
    }
    localStorage.setItem('householdId', household);
    localStorage.removeItem('currentHousehold');
  }
  const scripts = location.pathname === '/diary.html' ? ['diary.js'] : ['nutrition.js','app.js','nutrition-ui.js'];
  for (const name of scripts) {
    await new Promise((resolve,reject) => {
      const script = document.createElement('script');
      script.src = '/' + name;
      script.onload = resolve;
      script.onerror = () => reject(Error('Unable to load the application.'));
      document.head.append(script);
    });
  }
})().catch(error => {
  const message = document.createElement('p');
  message.setAttribute('role','alert');
  message.textContent = error.message;
  document.body.prepend(message);
});
