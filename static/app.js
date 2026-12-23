const role = document.querySelector('[name=role]');
if (role) {
  const group = document.querySelector('[name=group]');
  role.onchange = () => {
    group.required = role.value === 'donor';
    group.closest('label').hidden = !group.required;
  };
  role.onchange();
}
const banner = document.getElementById('urgent');
if (banner) setInterval(async () => {
  try {
    const response = await fetch('/alerts');
    if (response.redirected) return location.replace('/');
    if (!response.ok) throw Error();
    const groups = await response.json();
    banner.hidden = !groups.length;
    banner.textContent = 'Urgent requests · ' + groups.join(', ') + ' · Refresh records for updates or contact the centre.';
  } catch {
    banner.hidden = false;
    banner.textContent = 'Alerts offline. Refresh the page or contact the centre directly.';
  }
}, 30000);
document.addEventListener('submit', event => {
  const action = event.submitter?.value;
  if (['cancel','withdraw','decline','toggle','issue','discard','complete','verify','close'].includes(action)
      && !confirm('Confirm this change to the selected record?')) event.preventDefault();
});
