const TEST_URL = 'https://jasonli0616.github.io/tabs-test/';
const TEST_URL_2 = 'https://udityaprakash.github.io/tab-switch-counter/';
const power = document.getElementById('power-switch');
const pill = document.getElementById('state-pill');
const title = document.getElementById('status-title');
const description = document.getElementById('status-description');
const notice = document.getElementById('notice');
const accessCard = document.getElementById('access-card');
const grantAccess = document.getElementById('grant-access');
const ORIGINS = ['http://*/*', 'https://*/*'];

let enabled = false;

function render(value) {
  enabled = value;
  document.body.dataset.enabled = String(value);
  power.setAttribute('aria-checked', String(value));
  power.disabled = false;
  pill.textContent = value ? 'ON' : 'OFF';
  title.textContent = value ? 'Yoqilgan' : 'O‘chirilgan';
  description.textContent = value
    ? 'HTTP/HTTPS sahifalarda umumiy fokus signallari boshqariladi.'
    : 'Sahifalar odatdagidek ishlaydi.';
}

async function request(message) {
  const response = await chrome.runtime.sendMessage(message);
  if (!response?.ok) {
    throw new Error(response?.error || 'Kengaytma javob bermadi.');
  }
  return response;
}

async function initialize() {
  try {
    const response = await request({type: 'get-status'});
    render(response.enabled);
    await checkAccess();
  } catch (error) {
    notice.textContent = `Xatolik: ${error.message}`;
    notice.classList.add('error');
    title.textContent = 'Ulanmadi';
    description.textContent = 'Extensions sahifasida kengaytmani qayta yuklang.';
  }
}

async function checkAccess() {
  const allowed = await chrome.permissions.contains({origins: ORIGINS});
  accessCard.hidden = allowed;
  if (!allowed) notice.textContent = 'Sayt ruxsati cheklangan. ON hozir barcha sahifalarda ishlamaydi.';
  return allowed;
}

grantAccess.addEventListener('click', async () => {
  grantAccess.disabled = true;
  notice.classList.remove('error');
  notice.textContent = 'Brauzer ruxsat so‘rovi kutilmoqda…';
  try {
    const granted = await chrome.permissions.request({origins: ORIGINS});
    if (granted && await checkAccess()) {
      notice.textContent = 'Ruxsat berildi. Ochiq sahifalarni bir marta yangilang.';
    } else {
      notice.textContent = 'Ruxsat berilmadi. Extensions → Focus Guard → Site access → On all sites ni tanlang.';
    }
  } catch (error) {
    notice.textContent = `Ruxsat xatosi: ${error.message}. Extensions → Focus Guard → Site access ni tekshiring.`;
    notice.classList.add('error');
  } finally {
    grantAccess.disabled = false;
  }
});

power.addEventListener('click', async () => {
  power.disabled = true;
  notice.classList.remove('error');
  notice.textContent = 'Holat almashtirilmoqda…';
  try {
    const response = await request({type: 'set-status', enabled: !enabled});
    render(response.enabled);
    notice.textContent = 'Tayyor. Holat barcha ochiq tablarda yangilandi.';
  } catch (error) {
    power.disabled = false;
    notice.textContent = `Xatolik: ${error.message}`;
    notice.classList.add('error');
  }
});

document.getElementById('open-test').addEventListener('click', () => {
  chrome.tabs.create({url: TEST_URL});
});

document.getElementById('open-test-2').addEventListener('click', () => {
  chrome.tabs.create({url: TEST_URL_2});
});

initialize();
