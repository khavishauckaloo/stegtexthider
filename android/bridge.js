// On the phone, the app itself answers what the local server answers on a computer.
postJSON = async (path, body) => {
  await new Promise(done => setTimeout(done, 50));  // let the screen update first
  const data = JSON.parse(Android.call(path, JSON.stringify(body)));
  if (data.error) throw new Error(data.error);
  return data;
};
Object.defineProperty(navigator, 'clipboard', { value: { writeText: async text => Android.copy(text) } });
document.addEventListener('click', event => {
  if (event.target.id !== 'enc-download') return;
  event.stopPropagation();
  Android.save(document.getElementById('enc-result').value);
}, true);
