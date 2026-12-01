
// Existing Truth Checker v10 interface logic, separated from the HTML shell.
import { apiRequest, API_BASE_URL } from './api.js';

// Expose the API helper for the next integration stage.
window.truthCheckerApi = { apiRequest, baseUrl: API_BASE_URL };

const KEY = 'truthcheckers_demo_v6';

const seed = {
 products: [
  {code:'TC-COCA-001',name:'Coca-Cola 50cl',brand:'Coca-Cola',type:'LEGIT',approval:'APPROVED',expiry:'2027-12-31',batch:'CC-2026-01',manufacturer:'Coca-Cola Nigeria',regNumber:'DEMO-REG-001',production:'Lagos, Nigeria',image:'/coca-cola-reference.png',business:'Coca-Cola Nigeria Limited',safety:'Store in a cool, dry place.'},
  {code:'TC-RICE-002',name:'Golden Penny Rice 5kg',brand:'Golden Penny',type:'LEGIT',approval:'APPROVED',expiry:'2027-08-31',batch:'GP-2026-04',manufacturer:'Flour Mills of Nigeria',regNumber:'DEMO-REG-002',production:'Kano, Nigeria',image:'',safety:'Keep sealed and store in a cool, dry place.'},
  {code:'TC-FAKE-999',name:'Sample counterfeit item',brand:'Unknown',type:'FAKE',approval:'APPROVED'}
 ],
 counts:{},
 history:[],
 alerts:[],
 reports:[],
 settings:{threshold:5,email:'',phone:'',duplicateMinutes:5,duplicateDistanceKm:100},
 businesses:[]
};

let data;

try {
 data = JSON.parse(localStorage.getItem(KEY)) || JSON.parse(JSON.stringify(seed));
 data.businesses = data.businesses || [];
 data.reports = data.reports || [];
 data.alerts = data.alerts || [];
 data.authorityReview = data.authorityReview || [];
} catch(e) {
 data = JSON.parse(JSON.stringify(seed));
}

// Ready-to-test sample business and approved product.
if (!data.businesses.some(b => (b.businessName || '').toLowerCase() === 'coca-cola nigeria limited')) {
 data.businesses.push({
  businessName:'Coca-Cola Nigeria Limited',
  businessApproval:'APPROVED',
  sampleRecord:true
 });
}

const coke = data.products.find(p => p.code === 'TC-COCA-001');

if (coke) {
 coke.name = 'Coca-Cola Original Taste 50cl PET';
 coke.brand = 'Coca-Cola';
 coke.business = 'Coca-Cola Nigeria Limited';
 coke.approval = 'APPROVED';
 coke.type = 'LEGIT';
 coke.image = '/coca-cola-reference.png';
}

function persist() {
 localStorage.setItem(KEY, JSON.stringify(data));
 render();
}

function esc(s) {
 return String(s).replace(/[&<>"']/g, c => ({
  '&':'&amp;',
  '<':'&lt;',
  '>':'&gt;',
  '"':'&quot;',
  "'":'&#39;'
 }[c]));
}

function render() {
 const total = data.history.length;
 const flagged = Object.values(data.counts).filter(n => n > Number(data.settings.threshold)).length;

 ['totalScans','dashScans'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.textContent = total;
 });

 ['flaggedCount','dashFlags'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.textContent = flagged;
 });

 ['productCount','dashProducts'].forEach(id => {
  const el = document.getElementById(id);
  if (el) el.textContent = data.products.length;
 });

 const historyRows = document.getElementById('historyRows');
 if (historyRows) {
  historyRows.innerHTML = data.history.length
   ? data.history.slice().reverse().map(h => `<tr><td>${esc(h.time)}</td><td>${esc(h.code)}</td><td>${esc(h.name)}</td><td>${h.count}</td><td><span class="status ${h.status}">${h.status}</span></td></tr>`).join('')
   : '<tr><td colspan="5" class="muted">No scans yet.</td></tr>';
 }

 const productRows = document.getElementById('productRows');
 if (productRows) {
  productRows.innerHTML = data.products.map(p => `<tr><td>${esc(p.code)}</td><td>${esc(p.name)}</td><td><span class="status ${p.type}">${p.type}</span></td><td><button class="secondary" onclick="editProduct('${encodeURIComponent(p.code)}')">Edit</button> ${p.approval === 'PENDING' ? `<button onclick="approveProduct('${encodeURIComponent(p.code)}')">Approve</button>` : ''}</td></tr>`).join('');
 }

 const alerts = document.getElementById('alerts');
 if (alerts) {
  alerts.innerHTML = data.alerts.length
   ? data.alerts.slice().reverse().map(a => `<p><b>${esc(a.time)}</b> — ${esc(a.code)} reached ${a.count} scans. Alert destination: ${esc(a.destination || 'Not configured')}.</p>`).join('')
   : 'No alerts yet.';
 }

 const businessRows = document.getElementById('businessRows');
 if (businessRows) {
  businessRows.innerHTML = data.businesses.length
   ? data.businesses.map((b,i) => `<p><b>${esc(b.businessName || 'Business')}</b> — ${esc(b.cacNumber || 'No CAC number')} · <span class="status ${b.businessApproval === 'APPROVED' ? 'LEGIT' : 'SUSPICIOUS'}">${esc(b.businessApproval || 'PENDING ADMIN APPROVAL')}</span> ${b.businessApproval === 'APPROVED' ? '' : '<button class="secondary" onclick="approveBusiness('+i+')">Approve business</button>'}</p>`).join('')
   : 'No business registrations yet.';
 }

 const pBusiness = document.getElementById('pBusiness');
 const batchBusiness = document.getElementById('batchBusiness');
if (batchBusiness) {
  batchBusiness.innerHTML = '<option value="">Select an approved business</option>' + data.businesses.filter(b => b.businessApproval === 'APPROVED').map(b => `<option value="${esc(b.businessName)}">${esc(b.businessName)}</option>`).join('');
}
 if (pBusiness) {
  pBusiness.innerHTML = '<option value="">Select an approved business</option>' + data.businesses.filter(b => b.businessApproval === 'APPROVED').map(b => `<option value="${esc(b.businessName)}">${esc(b.businessName)}</option>`).join('');
 }

 const reportRows = document.getElementById('reportRows');
 if (reportRows) {
  reportRows.innerHTML = data.reports.length
   ? data.reports.slice().reverse().map(r => `<p><b>${esc(r.time)}</b> — ${esc(r.company || 'Company not supplied')} / ${esc(r.name || 'Product not specified')}: ${esc(r.details || r.reason || 'No details')} · ${esc(r.location || [r.country,r.state,r.area].filter(Boolean).join(', ') || 'Location not supplied')} ${r.imageName ? ' · Image: ' + esc(r.imageName) : ''} <span class="status SUSPICIOUS">${esc(r.status || 'PENDING REVIEW')}</span></p>`).join('')
   : 'No reports yet.';
 }

 const groups = {};
 data.reports.forEach(r => {
  const k = r.location || [r.country,r.state,r.area].filter(Boolean).join(', ') || 'Unknown';
  groups[k] = (groups[k] || 0) + 1;
 });

 const hotspotRows = document.getElementById('hotspotRows');
 if (hotspotRows) {
  hotspotRows.innerHTML = Object.entries(groups).length
   ? Object.entries(groups).map(([loc,n]) => `<p><b>${esc(loc)}</b> — ${n} report(s) ${n >= 3 ? '<span class="status FAKE">ESCALATED: AUTHORITY REVIEW</span>' : '<span class="status SUSPICIOUS">Monitoring</span>'}</p>`).join('')
   : 'No hotspots yet.';
 }

 const threshold = document.getElementById('threshold');
 const alertEmail = document.getElementById('alertEmail');
 const alertPhone = document.getElementById('alertPhone');

 if (threshold) threshold.value = data.settings.threshold;
 if (alertEmail) alertEmail.value = data.settings.email;
 if (alertPhone) alertPhone.value = data.settings.phone;
}

let pendingCode = '';

function distanceKm(a,b) {
 const R = 6371;
 const rad = x => x * Math.PI / 180;
 const dLat = rad(b.lat - a.lat);
 const dLon = rad(b.lon - a.lon);
 const x = Math.sin(dLat/2)**2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon/2)**2;
 return 2 * R * Math.asin(Math.sqrt(x));
}

function getLocation() {
 return new Promise(resolve => {
  if (!navigator.geolocation) return resolve(null);
  navigator.geolocation.getCurrentPosition(
   pos => resolve({lat:pos.coords.latitude,lon:pos.coords.longitude}),
   () => resolve(null),
   {enableHighAccuracy:true,timeout:5000,maximumAge:60000}
  );
 });
}


async function verify(raw) {
 const code = raw.trim();

 if (!code) {
  alert('Enter or scan a product code first.');
  return;
 }

 let lookup;

 try {
  lookup = await apiRequest(`/products/${encodeURIComponent(code)}`);
 } catch (error) {
  alert(`Could not connect to the Truth Checker database: ${error.message}`);
  return;
 }

 const p = lookup.product
  ? {
     ...lookup.product,
     regNumber: lookup.product.reg_number,
     type: lookup.product.product_type
    }
  : null;

 const location = await getLocation();

 data.counts[code] = (data.counts[code] || 0) + 1;

 const count = data.counts[code];
 const now = Date.now();

 const recentSame = data.history.filter(h =>
  h.code.toLowerCase() === code.toLowerCase() &&
  h.timestamp &&
  now - h.timestamp <= 5 * 60 * 1000 &&
  h.location &&
  location
 );

 const distant = recentSame.find(h =>
  distanceKm(h.location, location) >= 100
 );

 let status = !p || !lookup.registered ? 'SUSPICIOUS'
  : p.approval !== 'APPROVED' ? 'SUSPICIOUS'
  : p.type === 'FAKE' ? 'FAKE'
  : distant ? 'SUSPICIOUS'
  : 'LEGIT';

 const name = p ? p.name : 'Unknown product';

 const record = {
  time: new Date(now).toLocaleString(),
  timestamp: now,
  code,
  name,
  count,
  status,
  location
 };

 data.history.push(record);

 if (distant) {
  const a = {
   ...record,
   reason: 'Same code scanned at locations at least 100 km apart within 5 minutes',
   previousLocation: distant.location,
   destination: [data.settings.email, data.settings.phone].filter(Boolean).join(' / ') || 'Company review queue'
  };

  data.alerts.push(a);
  data.authorityReview = data.authorityReview || [];
  data.authorityReview.push({...a, status: 'REVIEW'});
 }

 if (count >= 5 && !distant) {
  data.alerts.push({
   ...record,
   reason: 'Repeated scans reached the 5-scan review threshold',
   destination: [data.settings.email, data.settings.phone].filter(Boolean).join(' / ') || 'Company review queue'
  });
 }

 persist();

 const box = document.getElementById('result');
 box.className = 'result show';

 box.innerHTML = `
  <div style="font-size:25px;font-weight:900;padding:15px;border-radius:12px;background:${status === 'LEGIT' ? '#e3f7ef' : '#ffe8e9'};color:${status === 'LEGIT' ? '#087f5b' : '#c4313d'}">
   ${status === 'LEGIT' ? '✓ PRODUCT APPROVED' : '⚠ PRODUCT FLAGGED'}
  </div>
  <h3 style="margin:12px 0 4px">${esc(name)}</h3>
  ${p && p.image ? `<img src="${esc(p.image)}" alt="Product image" style="width:130px;height:130px;object-fit:contain;border:1px solid var(--line);border-radius:10px">` : ''}
  <p>
   <b>Product code:</b> ${esc(code)}<br>
   <b>Expiry date:</b> ${esc(p && p.expiry || 'Not provided')}<br>
   <b>Batch number:</b> ${esc(p && p.batch || 'Not provided')}<br>
   <b>Manufacturer:</b> ${esc(p && p.manufacturer || 'Not provided')}<br>
   <b>Product registration number:</b> ${esc(p && p.regNumber || 'Not provided')}<br>
   <b>Production location:</b> ${esc(p && p.production || 'Not provided')}<br>
   <b>Safety tip:</b> ${esc(p && p.safety || 'Follow the instructions on the product label.')}<br>
   <b>Recorded scans:</b> ${count}<br>
   <b>Location check:</b> ${location ? 'Location captured' : 'Location unavailable'}
  </p>
  <p class="muted">
   ${distant
    ? 'URGENT: Same code scanned at a distant location within 5 minutes. Company alert created; authority escalation status: REVIEW.'
    : status === 'LEGIT'
    ? 'This code matches an admin-approved product record. A code match alone cannot prove the physical item is genuine.'
    : status === 'FAKE'
    ? 'This code is listed as a known fake. Human investigation is still required.'
    : 'Unknown, unapproved or flagged product. Do not rely on this item until investigated.'}
  </p>
  ${distant ? '<b style="color:#a56500">Duplicate-location alert recorded. Escalation status: REVIEW.</b>' : ''}
  <div class="actions">
   <button class="secondary" id="reportProductBtn">Report this product</button>
  </div>
 `;

 document.getElementById('reportProductBtn').onclick = () => {
  document.getElementById('reportCode').value = code;
  document.getElementById('reportName').value = name;
  document.querySelectorAll('.panel').forEach(x => x.classList.remove('active'));
  document.getElementById('report').classList.add('active');
 };

 pendingCode = '';
 document.getElementById('verifyBtn').disabled = true;
}


document.getElementById('verifyBtn').onclick = () => {
 if (pendingCode) verify(pendingCode);
};
document.getElementById('manualVerifyBtn').onclick = () => {
 const input = document.getElementById('manualProductCode');
 const code = input.value.trim();

 if (!code) {
  alert('Please enter a product code first.');
  return;
 }

 pendingCode = code;
 document.getElementById('scannedCode').textContent =
  'Entered product code: ' + code;

 document.getElementById('verifyBtn').disabled = false;

 verify(pendingCode);
};

document.getElementById('clearBtn').onclick = () => {
 pendingCode = '';
 document.getElementById('scannedCode').textContent = 'Waiting for product scan.';
 document.getElementById('verifyBtn').disabled = true;
 document.getElementById('result').className = 'result';
};

document.getElementById('saveProduct').onclick = async () => {
 const code = document.getElementById('pCode').value.trim();
 const name = document.getElementById('pName').value.trim();
 const brand = document.getElementById('pBrand').value.trim();
 const business = document.getElementById('pBusiness').value;

 if (!code || !name) {
  alert('Product code and name are required.');
  return;
 }

 if (!business) {
  alert('Only an admin-approved registered business can submit a product for approval. Approve a business first in Scan history.');
  return;
 }

 const saveButton = document.getElementById('saveProduct');
 saveButton.disabled = true;

 const productData = {
  code,
  name,
  brand,
  expiry: document.getElementById('pExpiry').value,
  batch: document.getElementById('pBatch').value,
  manufacturer: document.getElementById('pManufacturer').value,
  reg_number: document.getElementById('pRegNumber').value,
  production: document.getElementById('pProduction').value,
  image: document.getElementById('pImage').value,
  business,
  safety: document.getElementById('pSafety').value
 };

 try {
  const response = await apiRequest('/products', {
   method: 'POST',
   body: productData
  });

  const savedProduct = response.product;

  const localProduct = {
   ...savedProduct,
   regNumber: savedProduct.reg_number,
   type: savedProduct.product_type
  };

  const old = data.products.findIndex(
   p => p.code.toLowerCase() === code.toLowerCase()
  );

  if (old >= 0) {
   data.products[old] = localProduct;
  } else {
   data.products.push(localProduct);
  }

  persist();

  alert(response.message || 'Product submitted successfully. Awaiting admin approval.');

 } catch (error) {
  alert(`Product submission failed: ${error.message}`);
 } finally {
  saveButton.disabled = false;
 }
};


// Production batch creation is handled exclusively
// through the secure Company Portal workflow.
document.getElementById('clearProduct').onclick = () => {
 ['pCode','pName','pBrand','pExpiry','pBatch','pManufacturer','pRegNumber','pProduction','pImage','pSafety'].forEach(id => {
  document.getElementById(id).value = '';
 });
};

window.approveProduct = code => {
 const p = data.products.find(x => x.code === decodeURIComponent(code));
 if (!p) return;
 p.approval = 'APPROVED';
 persist();
 alert('Product approved and added to the verification system.');
};

window.approveBusiness = i => {
 if (!data.businesses[i]) return;
 data.businesses[i].businessApproval = 'APPROVED';
 persist();
 alert('Business approved. It can now submit products for admin product approval.');
};

window.openPanel = id => {
 document.querySelectorAll('.panel').forEach(x => x.classList.remove('active'));
 document.getElementById(id).classList.add('active');
 render();
 window.scrollTo({top:0,behavior:'smooth'});
};

window.editProduct = code => {
 let p = data.products.find(x => x.code === decodeURIComponent(code));
 if (!p) return;

 document.getElementById('pCode').value = p.code;
 document.getElementById('pName').value = p.name;
 document.getElementById('pBrand').value = p.brand;
 document.getElementById('pType').value = p.type;

 ['expiry','batch','manufacturer','regNumber','production','image','safety'].forEach(k => {
  const el = document.getElementById(({expiry:'pExpiry',batch:'pBatch',manufacturer:'pManufacturer',regNumber:'pRegNumber',production:'pProduction',image:'pImage',safety:'pSafety'})[k]);
  el.value = p[k] || '';
 });

 document.getElementById('pApproval').value = p.approval || 'APPROVED';
 document.getElementById('pBusiness').value = p.business || '';

 document.querySelectorAll('.panel').forEach(x => x.classList.remove('active'));
 document.getElementById('products').classList.add('active');
};

document.getElementById('saveSettings').onclick = () => {
 data.settings = {
  threshold:Math.max(1,Number(document.getElementById('threshold').value) || 5),
  email:document.getElementById('alertEmail').value.trim(),
  phone:document.getElementById('alertPhone').value.trim()
 };

 persist();
 alert('Demo settings saved.');
};

document.getElementById('resetData').onclick = () => {
 if (confirm('Clear all scan history and scan counts? Product records and settings will remain.')) {
  data.counts = {};
  data.history = [];
  data.alerts = [];
  data.reports = [];
  data.authorityReview = [];
  persist();
  document.getElementById('result').className = 'result';
 }
};

let stream = null;
let raf = null;

async function startCamera() {
 if (!('BarcodeDetector' in window)) {
  document.getElementById('placeholder').innerHTML = '▦<b>Camera scanning unavailable</b><span class="small">Please open this demo in a supported browser such as Chrome over HTTPS.</span>';
  return;
 }

 try {
  stream = await navigator.mediaDevices.getUserMedia({
   video:{facingMode:{ideal:'environment'}},
   audio:false
  });

  let v = document.getElementById('video');
  v.srcObject = stream;
  v.classList.remove('hidden');
  document.getElementById('placeholder').classList.add('hidden');

  await v.play();

  let detector = new BarcodeDetector({
   formats:['qr_code','ean_13','ean_8','upc_a','upc_e','code_128','code_39']
  });

  const scan = async () => {
   if (!stream) return;

   try {
    let codes = await detector.detect(v);

    if (codes.length) {
     stopCamera();
     pendingCode = codes[0].rawValue;
     document.getElementById('scannedCode').textContent = 'Scanned code: ' + pendingCode + ' — tap Verify product.';
     document.getElementById('verifyBtn').disabled = false;
     return;
    }
   } catch(e) {}

   raf = requestAnimationFrame(scan);
  };

  scan();

 } catch(e) {
  document.getElementById('placeholder').innerHTML = '▦<b>Camera permission needed</b><span class="small">Allow camera access in your browser settings and reload this page. Camera access requires HTTPS.</span>';
 }
}

function stopCamera() {
 if (raf) cancelAnimationFrame(raf);
 if (stream) stream.getTracks().forEach(t => t.stop());
 stream = null;

 let v = document.getElementById('video');
 v.srcObject = null;
 v.classList.add('hidden');
 document.getElementById('placeholder').classList.remove('hidden');
}

// User-submitted reports.
document.getElementById('submitReport').onclick = () => {
 const company = document.getElementById('reportCompany').value.trim();
 const name = document.getElementById('reportName').value.trim();
 const details = document.getElementById('reportDetails').value.trim();
 const country = document.getElementById('reportCountry').value;
 const state = document.getElementById('reportState').value.trim();
 const area = document.getElementById('reportArea').value.trim();
 const photo = document.getElementById('reportPhoto').files[0];

 if (!company || !details || !country || !state) {
  alert('Please complete company name, details, country and state.');
  return;
 }

 const location = [country,state,area].filter(Boolean).join(', ');

 data.reports.push({
  time:new Date().toLocaleString(),
  company,
  name,
  details,
  country,
  state,
  area,
  imageName:photo ? photo.name : '',
  location,
  status:'PENDING REVIEW'
 });

 const count = data.reports.filter(r =>
  (r.location || [r.country,r.state,r.area].filter(Boolean).join(', ')) === location
 ).length;

 if (count >= 3) {
  data.authorityReview.push({
   location,
   count,
   status:'REVIEW',
   time:new Date().toLocaleString()
  });
 }

 persist();

 document.getElementById('reportMessage').textContent =
  'Report submitted for admin review.' +
  (count >= 3 ? ' This location has reached the current demo hotspot review threshold.' : '');

 ['reportCompany','reportName','reportDetails','reportArea'].forEach(id => {
  document.getElementById(id).value = '';
 });

 document.getElementById('reportCountry').value = '';
 document.getElementById('reportState').innerHTML = '<option value="">Select country first</option>';
 document.getElementById('reportState').disabled = true;
 document.getElementById('reportPhoto').value = '';
};

// Business-led product comparison.
const compareFeatures = [
 'Logo',
 'Packaging match',
 'Product design match',
 'Spelling match',
 'Label match',
 'Layout match'
];

document.getElementById('compareChecks').innerHTML = compareFeatures.map(x =>
 `<label style="display:flex;align-items:center;gap:8px;font-weight:600"><input type="checkbox" class="compareCheck" value="${x}" style="width:auto"> ${x}</label>`
).join('');

const businessInput = document.getElementById('compareBusiness');
const businessOptions = document.getElementById('approvedBusinessOptions');
const productSelect = document.getElementById('compareProduct');

function approvedBusinesses() {
 return data.businesses.filter(b => b.businessApproval === 'APPROVED');
}

function refreshCompareBusinesses() {
 businessOptions.innerHTML = approvedBusinesses().map(b =>
  `<option value="${esc(b.businessName)}"></option>`
 ).join('');
}

function findCompareBusiness() {
 return approvedBusinesses().find(b =>
  (b.businessName || '').toLowerCase() === businessInput.value.trim().toLowerCase()
 );
}

function productsForBusiness(b) {
 return data.products.filter(p =>
  p.approval === 'APPROVED' &&
  (
   (p.business || '').toLowerCase() === (b.businessName || '').toLowerCase() ||
   (p.brand || '').toLowerCase() === (b.businessName || '').toLowerCase()
  )
 );
}

businessInput.addEventListener('input', () => {
 const b = findCompareBusiness();

 document.getElementById('productPickerWrap').classList.toggle('hidden',!b);
 document.getElementById('comparisonWorkspace').classList.add('hidden');
 document.getElementById('trustedProductInfo').textContent = '';
 productSelect.innerHTML = '<option value="">Choose a product</option>';

 if (!b) {
  document.getElementById('businessSearchHint').textContent = 'Choose an exact business name from the approved list.';
  return;
 }

 const products = productsForBusiness(b);

 document.getElementById('businessSearchHint').textContent = products.length
  ? `${products.length} approved product(s) found under ${b.businessName}.`
  : `No approved products are currently listed under ${b.businessName}.`;

 productSelect.innerHTML += '<option value="">Choose a product</option>' +
  products.map(p => `<option value="${esc(p.code)}">${esc(p.name)}</option>`).join('');
});

let selectedReference = null;

productSelect.addEventListener('change', () => {
 selectedReference = data.products.find(p => p.code === productSelect.value) || null;

 const info = document.getElementById('trustedProductInfo');

 document.getElementById('comparisonWorkspace').classList.toggle('hidden',!selectedReference);

 if (!selectedReference) {
  info.textContent = '';
  return;
 }

 info.innerHTML = `<b>Approved reference product:</b> ${esc(selectedReference.name)} · ${esc(selectedReference.business || selectedReference.brand || '')}<br>${selectedReference.image ? `<img src="${esc(selectedReference.image)}" alt="Business-approved reference product" style="width:150px;height:150px;object-fit:contain;border:1px solid var(--line);border-radius:10px;margin-top:8px">` : '<span class="small">No approved reference image has been added by this business yet. Comparison cannot proceed until one is provided.</span>'}`;
});

const uploadedImages = document.getElementById('userImages');

uploadedImages.addEventListener('change', () => {
 const wrap = document.getElementById('userPreviews');
 wrap.innerHTML = '';

 [...uploadedImages.files].forEach(file => {
  if (!file.type.startsWith('image/')) return;

  const url = URL.createObjectURL(file);
  const card = document.createElement('div');
  card.style.cssText = 'min-width:120px;max-width:160px';

  const img = document.createElement('img');
  img.src = url;
  img.alt = file.name;
  img.style.cssText = 'width:100%;height:130px;object-fit:contain;border:1px solid var(--line);border-radius:10px';

  const cap = document.createElement('p');
  cap.className = 'small muted';
  cap.textContent = file.name;

  card.append(img,cap);
  wrap.append(card);
});

});

async function fileToInlineData(file) {
 return new Promise((resolve,reject) => {
  const reader = new FileReader();

  reader.onload = () => {
   const result = String(reader.result);
   resolve({
    mimeType:file.type || 'image/jpeg',
    data:result.split(',')[1]
   });
  };

  reader.onerror = reject;
  reader.readAsDataURL(file);
 });
}

async function urlToInlineData(url) {
 const response = await fetch(url,{mode:'cors'});

 if (!response.ok) {
  throw new Error('Could not load the approved reference image.');
 }

 const blob = await response.blob();

 return fileToInlineData(new File([blob],'approved-reference',{
  type:blob.type || 'image/jpeg'
 }));
}

const featureLabels = [
 ['logo','Logo'],
 ['product_design','Product design'],
 ['label','Label'],
 ['packaging','Packaging'],
 ['spelling','Spelling'],
 ['layout','Layout']
];

function getFeatureStatus(item) {
 const status = String(item && item.status || '').toUpperCase();

 if (status === 'MATCH') {
  return {
   label:'✓ MATCH',
   color:'#16803c',
   background:'#e7f6ec'
  };
 }

 if (status === 'DIFFERENCE_FOUND') {
  return {
   label:'⚠ DIFFERENCE FOUND',
   color:'#c4313d',
   background:'#ffe8e9'
  };
 }

 return {
  label:'? UNABLE TO VERIFY',
  color:'#a56500',
  background:'#fff4dc'
 };
}

function getOverallRecommendation(geminiResults) {
 const statuses = [];

 geminiResults.forEach(x => {
  const inspection = x.result && x.result.feature_inspection || {};

  featureLabels.forEach(([key]) => {
   const item = inspection[key] || {};
   const status = String(item.status || '').toUpperCase();
   statuses.push(
    ['MATCH','DIFFERENCE_FOUND','UNABLE_TO_VERIFY'].includes(status)
     ? status
     : 'UNABLE_TO_VERIFY'
   );
  });
 });

 if (statuses.includes('DIFFERENCE_FOUND')) {
  return 'Visible differences were found in one or more inspected features. Send this product for human review before making an authenticity decision.';
 }

 if (statuses.includes('UNABLE_TO_VERIFY')) {
  return 'Some features could not be reliably verified. Request clearer photographs or send the product for human review.';
 }

 return 'No visible differences were detected in the inspected features. This does not prove authenticity. Verify the product batch, registration and supply-chain records.';
}

document.getElementById('runCompare').onclick = async () => {
 if (!compareCountry.value || !compareState.value) {
  alert('Please select an African country and state / region.');
  return;
 }

 if (!selectedReference || !selectedReference.image) {
  alert('This product does not yet have an approved business reference image.');
  return;
 }

 const chosen = [...document.querySelectorAll('.compareCheck:checked')].map(x => x.value);

 if (!chosen.length) {
  alert('Select at least one feature to compare.');
  return;
 }

 if (!uploadedImages.files.length) {
  alert('Upload at least one product photo to compare.');
  return;
 }

 const uploadedFiles = [...uploadedImages.files]
  .filter(file => file.type.startsWith('image/'))
  .slice(0,4);

 if (!uploadedFiles.length) {
  alert('Please upload a valid image file.');
  return;
 }

 const out = document.getElementById('compareResult');
 const button = document.getElementById('runCompare');

 button.disabled = true;
 button.textContent = 'Preparing image analysis...';

 out.className = 'result show';
 out.textContent = 'Preparing your images for AI inspection...';

 try {
  const reference = await urlToInlineData(selectedReference.image);

  const referenceBlob = await (
   await fetch(`data:${reference.mimeType};base64,${reference.data}`)
  ).blob();

  const referenceFile = new File(
   [referenceBlob],
   'approved-reference.jpg',
   {type:reference.mimeType || referenceBlob.type || 'image/jpeg'}
  );

  const geminiResults = [];

  for (let i = 0; i < uploadedFiles.length; i++) {
   button.textContent = `Gemini analysing image ${i+1} of ${uploadedFiles.length}...`;

   const formData = new FormData();
   formData.append('file',uploadedFiles[i]);
   formData.append('reference_file',referenceFile);

   const scan = await apiRequest('/scan',{
    method:'POST',
    body:formData
   });

   geminiResults.push({
    image:i+1,
    result:scan.result
   });
  }

  const overallRecommendation = getOverallRecommendation(geminiResults);

  out.innerHTML = `
   <h3>Product inspection results</h3>

   <p>Each uploaded image was inspected against the business-approved reference image.</p>

   ${geminiResults.map(x => {
    const inspection = x.result && x.result.feature_inspection || {};

    return `
     <h4>Uploaded image ${x.image}</h4>

     <div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:10px">

      ${featureLabels.map(([key,label]) => {
       const item = inspection[key] || {};
       const statusInfo = getFeatureStatus(item);
       const evidence = item.evidence || 'No reliable visual evidence was available for this feature.';

       return `
        <div style="border:1px solid var(--line);border-radius:10px;padding:12px;background:var(--card,#fff)">
         <b>${esc(label)}</b>

         <p style="display:inline-block;margin:8px 0;padding:5px 8px;border-radius:6px;background:${statusInfo.background};color:${statusInfo.color};font-weight:800;font-size:12px">
          ${statusInfo.label}
         </p>

         <p style="margin:5px 0 0;font-size:13px">${esc(evidence)}</p>
        </div>
       `;
      }).join('')}

     </div>
    `;
   }).join('')}

   <h4>Overall recommendation</h4>

   <p style="padding:12px;border:1px solid var(--line);border-radius:8px">
    ${esc(overallRecommendation)}
   </p>

   <hr>

   <p class="small muted">
    Business: ${esc(selectedReference.business || selectedReference.brand || '')}<br>
    Product: ${esc(selectedReference.name)}<br>
    Location: ${esc(compareState.value)}, ${esc(compareCountry.value)}<br>
    AI inspection: Gemini feature-by-feature analysis
   </p>

   <b style="color:#a56500">
    Important: Visual inspection does not prove that a product is genuine. Human review and supply-chain verification are still required.
   </b>
  `;

  data.comparisons = data.comparisons || [];

  data.comparisons.push({
   time:new Date().toLocaleString(),
   business:selectedReference.business || selectedReference.brand,
   product:selectedReference.name,
   country:compareCountry.value,
   state:compareState.value,
   features:chosen,
   summary:'Gemini feature-by-feature product inspection'
  });

  persist();

 } catch(error) {
  out.innerHTML = `<b style="color:#c4313d">AI comparison could not be completed.</b><p>${esc(error.message || 'Unexpected error')}</p><p>Check that the backend is running and that your internet connection is working.</p>`;
 } finally {
  button.disabled = false;
  button.textContent = 'Run AI image comparison';
 }
};

refreshCompareBusinesses();

document.getElementById('menuButton').addEventListener('click',e => {
 e.stopPropagation();
 document.getElementById('menuPanel').classList.toggle('hidden');
});

document.querySelectorAll('.menuItem').forEach(item => {
 item.addEventListener('click',() => {
  document.querySelectorAll('.panel').forEach(panel => panel.classList.remove('active'));
  document.getElementById(item.dataset.open).classList.add('active');
  document.getElementById('menuPanel').classList.add('hidden');
  render();
 });
});

document.addEventListener('click',e => {
 if (!e.target.closest('#menuPanel') && !e.target.closest('#menuButton')) {
  document.getElementById('menuPanel').classList.add('hidden');
 }
});

let wizardIndex = 0;

const wizard = document.getElementById('businessWizard');
const wizardSteps = [...wizard.querySelectorAll('.wizard-step')];
const wizardPills = [...document.querySelectorAll('.step-pill')];

const nafdacCategories = [
 'Food and Beverages',
 'Drugs and Medicines',
 'Cosmetics and Skincare',
 'Hair and Beauty Products',
 'Personal Care Products',
 'Medical Devices and Equipment',
 'Herbal Medicines',
 'Vitamins and Supplements',
 'Chemicals and Industrial Products',
 'Household Cleaning Products',
 'Pesticides and Agrochemicals',
 'Pet Products and Veterinary Supplies',
 'Packaged Drinking Water',
 'Food Additives',
 'Disinfectants and Sanitizers'
];

function showWizardStep() {
 wizardSteps.forEach((el,i) => el.classList.toggle('hidden',i !== wizardIndex));
 wizardPills.forEach((el,i) => el.classList.toggle('active',i === wizardIndex));

 document.getElementById('wizardBack').disabled = wizardIndex === 0;
 document.getElementById('wizardNext').classList.toggle('hidden',wizardIndex === 4);
 document.getElementById('wizardSubmit').classList.toggle('hidden',wizardIndex !== 4);
 document.getElementById('wizardStepLabel').textContent = `Step ${wizardIndex+1} of 5`;
}

function validateWizardStep() {
 const fields = [...wizardSteps[wizardIndex].querySelectorAll('input,select,textarea')]
  .filter(el => !el.disabled && el.type !== 'file' ? true : el.required);

 for (const field of fields) {
  if (field.required && !field.checkValidity()) {
   field.reportValidity();
   return false;
  }
 }

 if (wizardIndex === 2 && nafdacCategories.includes(document.getElementById('productCategory').value)) {
  const n = wizard.elements.namedItem('nafdacNumber');

  if (!n.value.trim()) {
   n.setCustomValidity('Enter the NAFDAC registration number for this category.');
   n.reportValidity();
   n.setCustomValidity('');
   return false;
  }
 }

 if (wizardIndex === 4) {
  const pass = wizard.elements.namedItem('password').value;
  const confirm = wizard.elements.namedItem('confirmPassword').value;

  if (pass !== confirm) {
   alert('Password and confirm password do not match.');
   return false;
  }
 }

 return true;
}

document.getElementById('wizardNext').onclick = () => {
 if (validateWizardStep()) {
  wizardIndex = Math.min(4,wizardIndex+1);
  showWizardStep();
 }
};

document.getElementById('wizardBack').onclick = () => {
 wizardIndex = Math.max(0,wizardIndex-1);
 showWizardStep();
};

function updateNafdacFields() {
 const applicable = nafdacCategories.includes(document.getElementById('productCategory').value);

 document.getElementById('nafdacFields').classList.toggle('hidden',!applicable);
 document.getElementById('nafdacDocumentFields').classList.toggle('hidden',!applicable);

 wizard.elements.namedItem('nafdacNumber').required = applicable;
 wizard.elements.namedItem('nafdacDocNumber').required = applicable;
 wizard.elements.namedItem('authorizationDoc').required = applicable;
}

document.getElementById('productCategory').onchange = updateNafdacFields;

wizard.onsubmit = async e => {
 e.preventDefault();

 if (!validateWizardStep()) return;

 const message = document.getElementById('businessMessage');
 const submitButton = document.getElementById('wizardSubmit');

 const payload = {
  business_name: wizard.elements.namedItem('businessName').value.trim(),
  business_type: wizard.elements.namedItem('businessType').value,
  cac_number: wizard.elements.namedItem('cacNumber').value.trim(),
  business_address: wizard.elements.namedItem('businessAddress').value.trim(),
  country: wizard.elements.namedItem('country').value,
  state: wizard.elements.namedItem('state').value,
  business_phone: wizard.elements.namedItem('businessPhone').value.trim(),
  business_email: wizard.elements.namedItem('businessEmail').value.trim().toLowerCase(),
  owner_name: wizard.elements.namedItem('ownerName').value.trim(),
  owner_email: wizard.elements.namedItem('ownerEmail').value.trim().toLowerCase()
 };

 submitButton.disabled = true;
 submitButton.textContent = 'Submitting...';
 message.textContent = 'Submitting your company application...';

 try {
  const result = await apiRequest('/companies/register', {
   method: 'POST',
   body: payload
  });

  const companyId = result.company?.id || 'Not provided';

  message.textContent =
   `${result.message} Application reference: ${companyId}. Product details, document uploads and administrator account setup are not yet connected to this submission.`;
    alert(`REGISTRATION SUCCESSFUL!\n\n${result.message}\n\nApplication reference: ${companyId}\n\nYour business is now awaiting administrator approval.`);

  wizard.reset();
  wizardIndex = 0;

  document.getElementById('nafdacFields').classList.add('hidden');
  document.getElementById('nafdacDocumentFields').classList.add('hidden');

  wizard.elements.namedItem('nafdacNumber').required = false;
  wizard.elements.namedItem('nafdacDocNumber').required = false;
  wizard.elements.namedItem('authorizationDoc').required = false;

  showWizardStep();

 } catch (error) {
  message.textContent = `Company registration failed: ${error.message}`;
 } finally {
  submitButton.disabled = false;
  submitButton.textContent = 'Submit registration';
 }
};

const africanCountries = [
 'Algeria','Angola','Benin','Botswana','Burkina Faso','Burundi','Cabo Verde','Cameroon',
 'Central African Republic','Chad','Comoros','Democratic Republic of the Congo',
 'Republic of the Congo','Côte d’Ivoire','Djibouti','Egypt','Equatorial Guinea','Eritrea',
 'Eswatini','Ethiopia','Gabon','The Gambia','Ghana','Guinea','Guinea-Bissau','Kenya',
 'Lesotho','Liberia','Libya','Madagascar','Malawi','Mali','Mauritania','Mauritius',
 'Morocco','Mozambique','Namibia','Niger','Nigeria','Rwanda','São Tomé and Príncipe',
 'Senegal','Seychelles','Sierra Leone','Somalia','South Africa','South Sudan','Sudan',
 'Tanzania','Togo','Tunisia','Uganda','Zambia','Zimbabwe'
];

const fallbackRegions = {
 Nigeria:['Abia','Adamawa','Akwa Ibom','Anambra','Bauchi','Bayelsa','Benue','Borno','Cross River','Delta','Ebonyi','Edo','Ekiti','Enugu','Gombe','Imo','Jigawa','Kaduna','Kano','Katsina','Kebbi','Kogi','Kwara','Lagos','Nasarawa','Niger','Ogun','Ondo','Osun','Oyo','Plateau','Rivers','Sokoto','Taraba','Yobe','Zamfara','Federal Capital Territory'],
 Ghana:['Ahafo','Ashanti','Bono','Bono East','Central','Eastern','Greater Accra','North East','Northern','Oti','Savannah','Upper East','Upper West','Volta','Western','Western North'],
 Kenya:['Baringo','Bomet','Bungoma','Busia','Elgeyo-Marakwet','Embu','Garissa','Homa Bay','Isiolo','Kajiado','Kakamega','Kericho','Kiambu','Kilifi','Kirinyaga','Kisii','Kisumu','Kitui','Kwale','Laikipia','Lamu','Machakos','Makueni','Mandera','Marsabit','Meru','Migori','Mombasa','Murang’a','Nairobi','Nakuru','Nandi','Narok','Nyamira','Nyandarua','Nyeri','Samburu','Siaya','Taita-Taveta','Tana River','Tharaka-Nithi','Trans Nzoia','Turkana','Uasin Gishu','Vihiga','Wajir','West Pokot'],
 'South Africa':['Eastern Cape','Free State','Gauteng','KwaZulu-Natal','Limpopo','Mpumalanga','North West','Northern Cape','Western Cape']
};

const regionCache = {};

const reportCountrySelect = document.getElementById('reportCountry');

reportCountrySelect.innerHTML = '<option value="">Select an African country</option>' +
 africanCountries.map(c => `<option value="${esc(c)}">${esc(c)}</option>`).join('');

reportCountrySelect.addEventListener('change',e =>
 populateRegionSelect(document.getElementById('reportState'),e.target.value)
);

async function populateRegionSelect(select,country) {
 select.disabled = true;
 select.innerHTML = '<option value="">Loading states / regions…</option>';

 if (!country) {
  select.innerHTML = '<option value="">Select country first</option>';
  return;
 }

 let regions = regionCache[country];

 if (!regions) {
  try {
   const response = await fetch('https://countriesnow.space/api/v0.1/countries/states',{
    method:'POST',
    headers:{'Content-Type':'application/json'},
    body:JSON.stringify({country})
   });

   if (!response.ok) throw new Error('Could not load regions');

   const payload = await response.json();

   regions = (payload.data && payload.data.states || [])
    .map(x => typeof x === 'string' ? x : x.name)
    .filter(Boolean);

   if (regions.length) regionCache[country] = regions;

  } catch(error) {
   regions = fallbackRegions[country] || [];
  }
 }

 if (!regions || !regions.length) {
  select.innerHTML = '<option value="">State list unavailable — please retry</option>';
  select.disabled = false;
  return;
 }

 select.innerHTML = '<option value="">Select state / region</option>' +
  regions.map(x => `<option value="${esc(x)}">${esc(x)}</option>`).join('');

 select.disabled = false;
}

document.getElementById('businessCountry').addEventListener('change',e =>
 populateRegionSelect(document.getElementById('businessState'),e.target.value)
);

const compareCountry = document.getElementById('compareCountry');
const compareState = document.getElementById('compareState');

compareCountry.addEventListener('change',() =>
 populateRegionSelect(compareState,compareCountry.value)
);

document.querySelectorAll('.backToScanner').forEach(btn => {
 btn.onclick = () => {
  document.querySelectorAll('.panel').forEach(panel => panel.classList.remove('active'));
  document.getElementById('scan').classList.add('active');
  window.scrollTo({top:0,behavior:'smooth'});
 };
});


// --------------------------------------------------
// ADMINISTRATOR LOGIN AND PRODUCTION BATCH REVIEW
// --------------------------------------------------

const adminKeyInput = document.getElementById('adminKey');
const adminLoginButton = document.getElementById('adminLogin');
const adminLoginMessage = document.getElementById('adminLoginMessage');
const adminWorkspace = document.getElementById('adminWorkspace');
const adminBatchMessage = document.getElementById('adminBatchMessage');
const adminBatchRows = document.getElementById('adminBatchRows');

function showAdminMessage(message, isError = false) {
  adminLoginMessage.textContent = message;
  adminLoginMessage.style.color = isError ? '#c4313d' : '';
  adminLoginMessage.classList.remove('hidden');
}

function setAdminSignedIn(signedIn) {
  adminWorkspace.classList.toggle('hidden', !signedIn);
  adminKeyInput.classList.toggle('hidden', signedIn);
  adminLoginButton.classList.toggle('hidden', signedIn);

  if (adminKeyInput.previousElementSibling?.tagName === 'LABEL') {
    adminKeyInput.previousElementSibling.classList.toggle('hidden', signedIn);
  }
}

async function loadPendingAdminBatches() {
  adminBatchMessage.textContent = 'Loading pending production batches...';
  adminBatchRows.innerHTML = '';

  try {
    const response = await apiRequest('/admin/batches/pending');
    const batches = Array.isArray(response.batches) ? response.batches : [];

    if (!batches.length) {
      adminBatchMessage.textContent = 'There are no pending production batches.';
      return;
    }

    adminBatchMessage.textContent = `${batches.length} pending production batch(es).`;

    adminBatchRows.innerHTML = batches.map(batch => `
      <div class="card" style="margin-top:12px">
        <h3>${esc(batch.name || 'Unnamed product')} — ${esc(batch.brand || 'Brand not provided')}</h3>

        <p><b>Batch number:</b> ${esc(batch.batch || 'Not provided')}</p>
        <p><b>Quantity:</b> ${esc(String(batch.quantity ?? 'Not provided'))}</p>
        <p><b>Manufacturer:</b> ${esc(batch.manufacturer || 'Not provided')}</p>
        <p><b>Registration number:</b> ${esc(batch.reg_number || 'Not provided')}</p>
        <p><b>Production:</b> ${esc(batch.production || 'Not provided')}</p>
        <p><b>Expiry:</b> ${esc(batch.expiry || 'Not provided')}</p>
        <p><b>Business:</b> ${esc(batch.business || 'Not provided')}</p>
        <p><b>Safety:</b> ${esc(batch.safety || 'Not provided')}</p>

        <label>Administrator review note</label>
        <textarea
          class="admin-review-note"
          data-batch-id="${esc(batch.id)}"
          rows="2"
          placeholder="Optional review note"
        ></textarea>

        <div class="actions">
          <button
            type="button"
            class="admin-review-action"
            data-approval="APPROVED"
            data-batch-id="${esc(batch.id)}"
          >Approve batch</button>

          <button
            type="button"
            class="secondary admin-review-action"
            data-approval="REJECTED"
            data-batch-id="${esc(batch.id)}"
          >Reject batch</button>
        </div>
      </div>
    `).join('');

  } catch (error) {
    adminBatchMessage.textContent = error.message || 'Could not load pending batches.';
  }
}

// --------------------------------------------------
// ADMIN: COMPANY APPLICATION REVIEW
// --------------------------------------------------

const adminCompanyMessage = document.getElementById('adminCompanyMessage');
const adminCompanyRows = document.getElementById('adminCompanyRows');
const loadPendingCompaniesButton = document.getElementById('loadPendingCompanies');

async function loadPendingCompanies() {
  adminCompanyMessage.textContent = 'Loading pending company applications...';
  adminCompanyRows.innerHTML = '';

  try {
    const response = await apiRequest('/admin/companies/pending');
    const companies = Array.isArray(response.companies)
      ? response.companies
      : [];

    if (!companies.length) {
      adminCompanyMessage.textContent =
        'There are currently no pending company applications.';
      return;
    }

    adminCompanyMessage.textContent =
      `${companies.length} pending company application(s).`;

    adminCompanyRows.innerHTML = companies.map(company => `
      <div class="card" style="margin-top:12px">
        <h3>${esc(company.business_name || 'Business name not provided')}</h3>

        <p><b>Business type:</b> ${esc(company.business_type || 'Not provided')}</p>
        <p><b>CAC number:</b> ${esc(company.cac_number || 'Not provided')}</p>
        <p><b>Address:</b> ${esc(company.business_address || 'Not provided')}</p>
        <p><b>Country:</b> ${esc(company.country || 'Not provided')}</p>
        <p><b>State:</b> ${esc(company.state || 'Not provided')}</p>
        <p><b>Business phone:</b> ${esc(company.business_phone || 'Not provided')}</p>
        <p><b>Business email:</b> ${esc(company.business_email || 'Not provided')}</p>
        <p><b>Owner:</b> ${esc(company.owner_name || 'Not provided')}</p>
        <p><b>Owner email:</b> ${esc(company.owner_email || 'Not provided')}</p>
        <p><b>Submitted:</b> ${esc(company.created_at || 'Not provided')}</p>
        <p><b>Status:</b> ${esc(company.status || 'PENDING')}</p>

        <div class="actions">
          <button
            type="button"
            class="admin-company-review-action"
            data-company-id="${esc(company.id)}"
            data-approval="APPROVED"
          >Approve Company</button>

          <button
            type="button"
            class="secondary admin-company-review-action"
            data-company-id="${esc(company.id)}"
            data-approval="REJECTED"
          >Reject Company</button>
        </div>
      </div>
    `).join('');

  } catch (error) {
    adminCompanyMessage.textContent =
      error.message || 'Could not load company applications.';
  }
}

loadPendingCompaniesButton.addEventListener(
  'click',
  loadPendingCompanies
);

adminCompanyRows.addEventListener('click', async event => {
  const button = event.target.closest('.admin-company-review-action');

  if (!button) return;

  const companyId = button.dataset.companyId;
  const approval = button.dataset.approval;

  const confirmed = window.confirm(
    `Are you sure you want to ${approval.toLowerCase()} this company application?`
  );

  if (!confirmed) return;

  button.disabled = true;

  try {
    const result = await apiRequest(
      `/admin/companies/${encodeURIComponent(companyId)}/review`,
      {
        method: 'PATCH',
        body: { approval }
      }
    );

    adminCompanyMessage.textContent =
      result.message || `Company ${approval.toLowerCase()} successfully.`;

    await loadPendingCompanies();

  } catch (error) {
    adminCompanyMessage.textContent =
      error.message || 'Company review failed.';

    button.disabled = false;
  }
});


adminLoginButton.addEventListener('click', async () => {
  const admin_key = adminKeyInput.value.trim();

  if (!admin_key) {
    showAdminMessage('Please enter your administrator key.', true);
    return;
  }

  adminLoginButton.disabled = true;

  try {
    await apiRequest('/admin/login', {
      method: 'POST',
      body: { admin_key }
    });

    adminKeyInput.value = '';
    setAdminSignedIn(true);
    showAdminMessage('Administrator login successful.');

    await loadPendingAdminBatches();

  } catch (error) {
    showAdminMessage(error.message || 'Administrator login failed.', true);
  } finally {
    adminLoginButton.disabled = false;
  }
});

document.getElementById('loadPendingBatches').addEventListener('click', loadPendingAdminBatches);

adminBatchRows.addEventListener('click', async event => {
  const button = event.target.closest('.admin-review-action');

  if (!button) return;

  const batchId = button.dataset.batchId;
  const approval = button.dataset.approval;

  const noteField = adminBatchRows.querySelector(
    `.admin-review-note[data-batch-id="${CSS.escape(batchId)}"]`
  );

  const confirmed = window.confirm(
    `Are you sure you want to ${approval.toLowerCase()} this entire production batch and all its units?`
  );

  if (!confirmed) return;

  button.disabled = true;

  try {
    const result = await apiRequest(
      `/admin/batches/${encodeURIComponent(batchId)}/review`,
      {
        method: 'PATCH',
        body: {
          approval,
          review_note: noteField?.value.trim() || null
        }
      }
    );

    adminBatchMessage.textContent = result.message || 'Batch review completed.';
    await loadPendingAdminBatches();

  } catch (error) {
    adminBatchMessage.textContent = error.message || 'Batch review failed.';
    button.disabled = false;
  }
});

document.getElementById('adminLogout').addEventListener('click', async () => {
  try {
    await apiRequest('/admin/logout', { method: 'POST' });
  } catch (error) {
    // The server session may already have expired.
  }

  setAdminSignedIn(false);
  adminBatchRows.innerHTML = '';
  adminBatchMessage.textContent = '';
  showAdminMessage('You have been logged out.');
});

(async () => {
  try {
    await apiRequest('/admin/session');

    setAdminSignedIn(true);
    showAdminMessage('Administrator session restored.');

    await loadPendingAdminBatches();
    

  } catch (error) {
    // No active administrator session. Login remains available.
  }
})();

showWizardStep();
render();
startCamera();

// ==================================================
// SECURE COMPANY PORTAL INTEGRATION
// ==================================================

const companyLoginSection = document.getElementById('companyLoginSection');
const companyWorkspace = document.getElementById('companyWorkspace');
const companyLoginMessage = document.getElementById('companyLoginMessage');
const companyWelcome = document.getElementById('companyWelcome');

const companyPinSetupSection = document.getElementById('companyPinSetupSection');
const companyPinVerifySection = document.getElementById('companyPinVerifySection');
const companyOtpSection = document.getElementById('companyOtpSection');

const companyStatus = document.getElementById('companyStatus');
const companyBatchResult = document.getElementById('companyBatchResult');
const companyCreateBatchButton = document.getElementById('companyCreateBatchButton');

let companyAdminSession = null;
let companyPinVerified = false;
let companyOtpVerified = false;

function showCompanyMessage(element, message, isError = false) {
  element.textContent = message;
  element.classList.remove('hidden');
  element.style.color = isError ? '#b42318' : '#167a3e';
}

function hideCompanyMessage(element) {
  element.textContent = '';
  element.classList.add('hidden');
}

function resetCompanySecurity() {
  companyPinVerified = false;
  companyOtpVerified = false;

  companyPinVerifySection.classList.remove('hidden');
  companyOtpSection.classList.add('hidden');

  companyCreateBatchButton.disabled = true;

  document.getElementById('companyPin').value = '';
  document.getElementById('companyOtp').value = '';
}

function updateCompanySecurityUI() {
  if (!companyAdminSession) return;

  const pinConfigured = companyAdminSession.pin_configured;

  companyPinSetupSection.classList.toggle('hidden', pinConfigured);
  companyPinVerifySection.classList.toggle('hidden', !pinConfigured);
  companyOtpSection.classList.add('hidden');

  companyCreateBatchButton.disabled = true;

  if (pinConfigured) {
    showCompanyMessage(
      companyStatus,
      'Your PIN is configured. Verify it before requesting a production authorization code.'
    );
  } else {
    showCompanyMessage(
      companyStatus,
      'First-time setup: request an email code to configure your six-digit security PIN.'
    );
  }
}

async function loadCompanySession() {
  const response = await apiRequest('/companies/admins/session');

  companyAdminSession = response;

  companyLoginSection.classList.add('hidden');
  companyWorkspace.classList.remove('hidden');

  companyWelcome.textContent =
    `Welcome, ${response.full_name} (${response.email})`;

  updateCompanySecurityUI();

  return response;
}

// COMPANY ADMIN LOGIN

document.getElementById('companyLoginButton').addEventListener('click', async () => {
  const email = document.getElementById('companyLoginEmail').value.trim();
  const password = document.getElementById('companyLoginPassword').value;

  hideCompanyMessage(companyLoginMessage);

  if (!email || !password) {
    showCompanyMessage(
      companyLoginMessage,
      'Enter your registered email and password.',
      true
    );
    return;
  }

  const button = document.getElementById('companyLoginButton');
  button.disabled = true;

  try {
    await apiRequest('/companies/admins/login', {
      method: 'POST',
      body: { email, password }
    });

    await loadCompanySession();

    showCompanyMessage(
      companyStatus,
      'Login successful. Complete your security verification.'
    );

  } catch (error) {
    showCompanyMessage(companyLoginMessage, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// FIRST-TIME PIN SETUP: REQUEST EMAIL OTP

document.getElementById('companyRequestPinSetupOtpButton').addEventListener('click', async () => {
  const button = document.getElementById('companyRequestPinSetupOtpButton');
  button.disabled = true;

  try {
    const response = await apiRequest(
      '/companies/admins/request-pin-setup-otp',
      { method: 'POST' }
    );

    showCompanyMessage(companyStatus, response.message);
  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// FIRST-TIME PIN SETUP

document.getElementById('companySetupPinButton').addEventListener('click', async () => {
  const pin = document.getElementById('companyNewPin').value.trim();
  const confirmPin = document.getElementById('companyConfirmPin').value.trim();
  const otp_code = document.getElementById('companyPinSetupOtp').value.trim();

  if (!/^\d{6}$/.test(pin)) {
    showCompanyMessage(companyStatus, 'Your PIN must contain exactly six digits.', true);
    return;
  }

  if (pin !== confirmPin) {
    showCompanyMessage(companyStatus, 'The two PIN entries do not match.', true);
    return;
  }

  if (!/^\d{6}$/.test(otp_code)) {
    showCompanyMessage(companyStatus, 'Enter the six-digit email verification code.', true);
    return;
  }

  const button = document.getElementById('companySetupPinButton');
  button.disabled = true;

  try {
    const response = await apiRequest('/companies/admins/setup-pin', {
      method: 'POST',
      body: { pin, otp_code }
    });

    showCompanyMessage(companyStatus, response.message || 'Security PIN configured successfully.');

    document.getElementById('companyNewPin').value = '';
    document.getElementById('companyConfirmPin').value = '';
    document.getElementById('companyPinSetupOtp').value = '';

    await loadCompanySession();

  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// VERIFY COMPANY ADMIN PIN

document.getElementById('companyVerifyPinButton').addEventListener('click', async () => {
  const pin = document.getElementById('companyPin').value.trim();

  if (!/^\d{6}$/.test(pin)) {
    showCompanyMessage(companyStatus, 'Enter your six-digit administrator PIN.', true);
    return;
  }

  const button = document.getElementById('companyVerifyPinButton');
  button.disabled = true;

  try {
    const response = await apiRequest('/companies/admins/verify-pin', {
      method: 'POST',
      body: { pin }
    });

    companyPinVerified = true;

    companyPinVerifySection.classList.add('hidden');
    companyOtpSection.classList.remove('hidden');

    showCompanyMessage(
      companyStatus,
      response.message || 'PIN verified. Request your email security code.'
    );

  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// REQUEST SENSITIVE-ACTION EMAIL OTP

document.getElementById('companyRequestOtpButton').addEventListener('click', async () => {
  if (!companyPinVerified) {
    showCompanyMessage(companyStatus, 'Verify your PIN first.', true);
    return;
  }

  const button = document.getElementById('companyRequestOtpButton');
  button.disabled = true;

  try {
    const response = await apiRequest(
      '/companies/admins/request-sensitive-action-otp',
      { method: 'POST' }
    );

    showCompanyMessage(companyStatus, response.message);

  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// VERIFY SENSITIVE-ACTION EMAIL OTP

document.getElementById('companyVerifyOtpButton').addEventListener('click', async () => {
  const code = document.getElementById('companyOtp').value.trim();

  if (!/^\d{6}$/.test(code)) {
    showCompanyMessage(companyStatus, 'Enter the six-digit email security code.', true);
    return;
  }

  const button = document.getElementById('companyVerifyOtpButton');
  button.disabled = true;

  try {
    const response = await apiRequest(
      '/companies/admins/verify-sensitive-action-otp',
      {
        method: 'POST',
        body: { code }
      }
    );

    companyOtpVerified = true;
    companyCreateBatchButton.disabled = false;

    showCompanyMessage(
      companyStatus,
      response.message + ' You may now create one production batch.'
    );

  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// LOAD APPROVED CATALOGUE PRODUCTS

document.getElementById('companyLoadCatalogueButton').addEventListener('click', async () => {
  const button = document.getElementById('companyLoadCatalogueButton');
  const select = document.getElementById('companyCatalogueProduct');

  button.disabled = true;

  try {
    const response = await apiRequest('/companies/admins/catalogue-products');

    select.innerHTML = '<option value="">Select an approved product</option>';

    for (const product of response.products || []) {
      const option = document.createElement('option');
      option.value = product.id;

      option.textContent = [
        product.product_name,
        product.brand_name
      ].filter(Boolean).join(' — ');

      select.appendChild(option);
    }

    if (!response.products || response.products.length === 0) {
      showCompanyMessage(
        companyStatus,
        'No approved catalogue products are available yet.'
      );
    } else {
      showCompanyMessage(
        companyStatus,
        `${response.products.length} approved catalogue product(s) loaded.`
      );
    }

  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
  } finally {
    button.disabled = false;
  }
});

// DOWNLOAD GENERATED CODES AS CSV

function downloadCompanyBatchCodes(codes, batchNumber) {
  if (!Array.isArray(codes) || codes.length === 0) return;

  const csvRows = [
    ['Batch Number', 'Verification Code'],
    ...codes.map(code => [batchNumber, code])
  ];

  const csv = csvRows.map(row =>
    row.map(value => `"${String(value).replace(/"/g, '""')}"`).join(',')
  ).join('\r\n');

  const blob = new Blob([csv], {
    type: 'text/csv;charset=utf-8;'
  });

  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');

  link.href = url;
  link.download = `${batchNumber}-verification-codes.csv`;

  document.body.appendChild(link);
  link.click();
  link.remove();

  URL.revokeObjectURL(url);
}

// CREATE PRODUCTION BATCH

document.getElementById('companyCreateBatchButton').addEventListener('click', async () => {
  if (!companyOtpVerified) {
    showCompanyMessage(companyStatus, 'Complete PIN and email OTP verification first.', true);
    return;
  }

  const catalogue_product_id = document.getElementById('companyCatalogueProduct').value;
  const batch = document.getElementById('companyBatchNumber').value.trim();
  const quantity = Number(document.getElementById('companyBatchQuantity').value);
  const production = document.getElementById('companyProductionDate').value;
  const expiry = document.getElementById('companyExpiryDate').value;

  if (!catalogue_product_id || !batch || !production || !expiry) {
    showCompanyMessage(companyStatus, 'Complete all production batch fields.', true);
    return;
  }

  if (!Number.isInteger(quantity) || quantity < 1 || quantity > 10000) {
    showCompanyMessage(companyStatus, 'Quantity must be between 1 and 10,000.', true);
    return;
  }

  if (expiry <= production) {
    showCompanyMessage(companyStatus, 'Expiry date must be later than production date.', true);
    return;
  }

  const button = companyCreateBatchButton;
  button.disabled = true;

  try {
    const response = await apiRequest('/batches', {
      method: 'POST',
      body: {
        catalogue_product_id,
        batch,
        quantity,
        production,
        expiry
      }
    });

    companyOtpVerified = false;
    companyPinVerified = false;

    showCompanyMessage(companyBatchResult, response.message);

    const codes = response.generated_codes || [];

    const codeList = document.createElement('div');
    const heading = document.createElement('h4');
    heading.textContent = 'Generated verification codes';
    codeList.appendChild(heading);

    const codeText = document.createElement('textarea');
    codeText.readOnly = true;
    codeText.rows = Math.min(Math.max(codes.length, 4), 12);
    codeText.style.width = '100%';
    codeText.value = codes.join('\n');
    codeList.appendChild(codeText);

    companyBatchResult.appendChild(codeList);

    if (codes.length > 0) {
      downloadCompanyBatchCodes(codes, batch);
    }

    companyPinVerifySection.classList.remove('hidden');
    companyOtpSection.classList.add('hidden');
    companyCreateBatchButton.disabled = true;

    document.getElementById('companyPin').value = '';
    document.getElementById('companyOtp').value = '';

    showCompanyMessage(
      companyStatus,
      'Batch created. It is awaiting independent Truth Checker approval. Verify your PIN and OTP again before creating another batch.'
    );

  } catch (error) {
    showCompanyMessage(companyStatus, error.message, true);
    companyCreateBatchButton.disabled = false;
  }
});

// COMPANY ADMIN LOGOUT

document.getElementById('companyLogoutButton').addEventListener('click', async () => {
  try {
    await apiRequest('/companies/admins/logout', {
      method: 'POST'
    });
  } catch (error) {
    // The session may already have expired.
  }

  companyAdminSession = null;
  companyPinVerified = false;
  companyOtpVerified = false;

  companyWorkspace.classList.add('hidden');
  companyLoginSection.classList.remove('hidden');

  document.getElementById('companyLoginPassword').value = '';
  document.getElementById('companyPin').value = '';
  document.getElementById('companyOtp').value = '';

  companyCreateBatchButton.disabled = true;

  hideCompanyMessage(companyStatus);
  hideCompanyMessage(companyBatchResult);

  showCompanyMessage(companyLoginMessage, 'You have been logged out.');
});

// RESTORE AN EXISTING COMPANY ADMIN SESSION

(async () => {
  try {
    await loadCompanySession();
  } catch (error) {
    // No active company administrator session.
    companyWorkspace.classList.add('hidden');
    companyLoginSection.classList.remove('hidden');
  }
})();

// Production batches require fresh authorization.
companyCreateBatchButton.disabled = true;
