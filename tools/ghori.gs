// আতঙ্ক ঘড়ি: সকাল ৯টায় শর্ট, সন্ধ্যে ৭টায় বড় ভিডিও
const REPO = 'abirkusum1920-cell/suri-bhoot';
const P = () => PropertiesService.getScriptProperties();
const now_ = f => Utilities.formatDate(new Date(), 'Asia/Kolkata', f);

function api_(path, opt) {
  opt = opt || {};
  opt.muteHttpExceptions = true;
  opt.headers = {Authorization: 'Bearer ' + P().getProperty('GH_TOKEN')};
  return UrlFetchApp.fetch('https://api.github.com/repos/' + REPO + '/actions/workflows/make-video.yml' + path, opt);
}

function go_(kind, at) {
  const h = Number(now_('H')), day = now_('yyyy-MM-dd');
  if (h < at || h >= at + 2 || P().getProperty(kind) === day) return;
  const code = api_('/dispatches', {method: 'post', contentType: 'application/json',
    payload: JSON.stringify({ref: 'main', inputs: {kind: kind, trigger: 'auto'}})}).getResponseCode();
  if (code < 300) P().setProperty(kind, day);
  else if (P().getProperty('mail') !== day) {
    P().setProperty('mail', day);
    MailApp.sendEmail(Session.getEffectiveUser().getEmail(), 'আতঙ্ক ঘড়ি: ভিডিও চালু হয়নি', 'কোড ' + code + '। Claude-কে জানান।');
  }
}

function tick() {
  go_('short', 7);
  go_('long', 17);
}

function setup() {
  const code = api_('').getResponseCode();
  if (code !== 200) { Logger.log('❌ চাবিতে সমস্যা: ' + code); return; }
  ScriptApp.getProjectTriggers().forEach(t => ScriptApp.deleteTrigger(t));
  if (Number(now_('H')) >= 17) P().setProperty('long', now_('yyyy-MM-dd'));
  ScriptApp.newTrigger('tick').timeBased().everyMinutes(10).create();
  Logger.log('✅ ঘড়ি চালু');
}
