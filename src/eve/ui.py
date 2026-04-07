def get_ui_html() -> str:
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>EVE MCP Explorer</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body { font-family: 'Segoe UI', system-ui, sans-serif; background: #0d1117; color: #c9d1d9; min-height: 100vh; }
  header { background: #161b22; border-bottom: 1px solid #30363d; padding: 16px 24px; display: flex; align-items: center; gap: 12px; }
  header h1 { font-size: 1.2rem; font-weight: 600; color: #e6edf3; }
  .status-dot { width: 10px; height: 10px; border-radius: 50%; background: #6e7681; flex-shrink: 0; }
  .status-dot.green { background: #3fb950; }
  .status-dot.red { background: #f85149; }
  .status-info { font-size: 0.85rem; color: #8b949e; margin-left: auto; }
  main { max-width: 960px; margin: 0 auto; padding: 24px 16px; }
  .section { margin-bottom: 24px; border: 1px solid #30363d; border-radius: 8px; overflow: hidden; }
  .section-header { background: #161b22; padding: 14px 18px; cursor: pointer; display: flex; align-items: center; justify-content: space-between; user-select: none; }
  .section-header:hover { background: #1c2128; }
  .section-header h2 { font-size: 1rem; font-weight: 600; color: #e6edf3; }
  .section-header .toggle { color: #8b949e; font-size: 0.85rem; transition: transform 0.2s; }
  .section-header.collapsed .toggle { transform: rotate(-90deg); }
  .section-body { padding: 16px; display: flex; flex-direction: column; gap: 16px; }
  .section-body.hidden { display: none; }
  .card { background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 16px; }
  .card h3 { font-size: 0.95rem; font-weight: 600; color: #e6edf3; margin-bottom: 4px; }
  .card .desc { font-size: 0.8rem; color: #8b949e; margin-bottom: 12px; }
  .form-row { display: flex; flex-direction: column; gap: 4px; margin-bottom: 10px; }
  .form-row label { font-size: 0.78rem; color: #8b949e; }
  .form-row input, .form-row textarea { background: #0d1117; border: 1px solid #30363d; border-radius: 4px; color: #c9d1d9; padding: 6px 10px; font-size: 0.85rem; width: 100%; font-family: inherit; }
  .form-row input:focus, .form-row textarea:focus { outline: none; border-color: #388bfd; }
  .form-row textarea { resize: vertical; min-height: 60px; }
  .confirm-row { display: flex; align-items: center; gap: 8px; margin-bottom: 12px; font-size: 0.82rem; color: #f0883e; }
  .confirm-row input[type=checkbox] { width: 14px; height: 14px; cursor: pointer; }
  .btn { background: #238636; color: #fff; border: none; border-radius: 4px; padding: 7px 16px; font-size: 0.85rem; cursor: pointer; font-weight: 500; }
  .btn:hover { background: #2ea043; }
  .btn:disabled { background: #21262d; color: #484f58; cursor: not-allowed; }
  .btn.danger { background: #da3633; }
  .btn.danger:hover { background: #f85149; }
  .result { margin-top: 12px; background: #0d1117; border: 1px solid #30363d; border-radius: 4px; padding: 10px; font-family: 'Courier New', monospace; font-size: 0.78rem; color: #7ee787; white-space: pre-wrap; word-break: break-all; max-height: 300px; overflow-y: auto; display: none; }
  .result.error { color: #f85149; }
  .result.visible { display: block; }
  .loading { color: #8b949e; font-style: italic; }
</style>
</head>
<body>
<header>
  <div class="status-dot" id="statusDot"></div>
  <h1>EVE MCP Explorer</h1>
  <div class="status-info" id="statusInfo">Loading...</div>
</header>
<main>

  <!-- Character -->
  <div class="section">
    <div class="section-header" onclick="toggleSection(this)">
      <h2>Character</h2><span class="toggle">&#9660;</span>
    </div>
    <div class="section-body">
      <div class="card">
        <h3>Get Character Overview</h3>
        <div class="desc">Get character info, corporation, alliance, current location, and current ship.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/character')">Call</button>
        <div class="result"></div>
      </div>
    </div>
  </div>

  <!-- Assets -->
  <div class="section">
    <div class="section-header" onclick="toggleSection(this)">
      <h2>Assets</h2><span class="toggle">&#9660;</span>
    </div>
    <div class="section-body">
      <div class="card">
        <h3>Get Assets</h3>
        <div class="desc">Get all assets owned by your character.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/assets')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Get Asset Locations</h3>
        <div class="desc">Resolve the names/locations of specific asset item IDs.</div>
        <div class="form-row">
          <label>Item IDs (comma-separated)</label>
          <input type="text" placeholder="1000000000001, 1000000000002" data-field="item_ids">
        </div>
        <button class="btn" onclick="callAPI(this, 'POST', '/api/assets/locations', {item_ids: parseIds(this)})">Call</button>
        <div class="result"></div>
      </div>
    </div>
  </div>

  <!-- Skills -->
  <div class="section">
    <div class="section-header" onclick="toggleSection(this)">
      <h2>Skills</h2><span class="toggle">&#9660;</span>
    </div>
    <div class="section-body">
      <div class="card">
        <h3>Get Skills</h3>
        <div class="desc">Get all trained skills and total skill points.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/skills')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Get Skill Queue</h3>
        <div class="desc">Get the current skill training queue.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/skills/queue')">Call</button>
        <div class="result"></div>
      </div>
    </div>
  </div>

  <!-- Wallet -->
  <div class="section">
    <div class="section-header" onclick="toggleSection(this)">
      <h2>Wallet</h2><span class="toggle">&#9660;</span>
    </div>
    <div class="section-body">
      <div class="card">
        <h3>Get Wallet Balance</h3>
        <div class="desc">Get current ISK wallet balance.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/wallet/balance')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Get Wallet Transactions</h3>
        <div class="desc">Get recent market transaction history.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/wallet/transactions')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Get Wallet Journal</h3>
        <div class="desc">Get wallet journal entries.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/wallet/journal')">Call</button>
        <div class="result"></div>
      </div>
    </div>
  </div>

  <!-- Mail -->
  <div class="section">
    <div class="section-header" onclick="toggleSection(this)">
      <h2>Mail</h2><span class="toggle">&#9660;</span>
    </div>
    <div class="section-body">
      <div class="card">
        <h3>Get Mail List</h3>
        <div class="desc">Get inbox mail list.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/mail')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Get Mail</h3>
        <div class="desc">Read a specific mail by ID.</div>
        <div class="form-row">
          <label>Mail ID</label>
          <input type="number" placeholder="12345678" data-field="mail_id">
        </div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/mail/' + getField(this, 'mail_id'))">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Get Notifications</h3>
        <div class="desc">Get character notifications.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/notifications')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Send Mail</h3>
        <div class="desc">Send a mail to one or more recipients.</div>
        <div class="form-row">
          <label>Subject</label>
          <input type="text" placeholder="Hello" data-field="subject">
        </div>
        <div class="form-row">
          <label>Body</label>
          <textarea placeholder="Message body..." data-field="body"></textarea>
        </div>
        <div class="form-row">
          <label>Recipient IDs (comma-separated)</label>
          <input type="text" placeholder="90000001, 90000002" data-field="recipient_ids">
        </div>
        <div class="form-row">
          <label>Recipient Type</label>
          <input type="text" placeholder="character" value="character" data-field="recipient_type">
        </div>
        <div class="confirm-row">
          <input type="checkbox" id="confirmSendMail" onchange="toggleConfirmBtn(this)">
          <label for="confirmSendMail">I confirm I want to send this mail</label>
        </div>
        <button class="btn" disabled onclick="callAPI(this, 'POST', '/api/mail/send', {
          subject: getField(this, 'subject'),
          body: getField(this, 'body'),
          recipient_ids: parseIds(this),
          recipient_type: getField(this, 'recipient_type'),
          confirm: true
        })">Send Mail</button>
        <div class="result"></div>
      </div>
    </div>
  </div>

  <!-- Market -->
  <div class="section">
    <div class="section-header" onclick="toggleSection(this)">
      <h2>Market</h2><span class="toggle">&#9660;</span>
    </div>
    <div class="section-body">
      <div class="card">
        <h3>Get Market Orders</h3>
        <div class="desc">Get active buy and sell market orders.</div>
        <button class="btn" onclick="callAPI(this, 'GET', '/api/market/orders')">Call</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Place Market Order</h3>
        <div class="desc">Place a buy or sell market order.</div>
        <div class="form-row">
          <label>Type ID</label>
          <input type="number" placeholder="35" data-field="type_id">
        </div>
        <div class="form-row">
          <label>Price (ISK)</label>
          <input type="number" step="0.01" placeholder="1000000.00" data-field="price">
        </div>
        <div class="form-row">
          <label>Volume</label>
          <input type="number" placeholder="100" data-field="volume">
        </div>
        <div class="form-row">
          <label>Station ID</label>
          <input type="number" placeholder="60003760" data-field="station_id">
        </div>
        <div class="form-row">
          <label>Duration (days)</label>
          <input type="number" placeholder="90" data-field="duration">
        </div>
        <div class="form-row">
          <label>Order Type</label>
          <input type="text" placeholder="sell" data-field="order_type">
        </div>
        <div class="confirm-row">
          <input type="checkbox" id="confirmPlaceOrder" onchange="toggleConfirmBtn(this)">
          <label for="confirmPlaceOrder">I confirm I want to place this order</label>
        </div>
        <button class="btn" disabled onclick="callAPI(this, 'POST', '/api/market/orders', {
          type_id: parseInt(getField(this, 'type_id')),
          price: parseFloat(getField(this, 'price')),
          volume: parseInt(getField(this, 'volume')),
          is_buy_order: getField(this, 'order_type').toLowerCase() === 'buy',
          duration: parseInt(getField(this, 'duration')),
          station_id: parseInt(getField(this, 'station_id')),
          confirm: true
        })">Place Order</button>
        <div class="result"></div>
      </div>
      <div class="card">
        <h3>Cancel Market Order</h3>
        <div class="desc">Cancel an active market order by ID.</div>
        <div class="form-row">
          <label>Order ID</label>
          <input type="number" placeholder="1234567890" data-field="order_id">
        </div>
        <div class="confirm-row">
          <input type="checkbox" id="confirmCancelOrder" onchange="toggleConfirmBtn(this)">
          <label for="confirmCancelOrder">I confirm I want to cancel this order</label>
        </div>
        <button class="btn danger" disabled onclick="callAPI(this, 'DELETE', '/api/market/orders/' + getField(this, 'order_id'), {confirm: true})">Cancel Order</button>
        <div class="result"></div>
      </div>
    </div>
  </div>

</main>
<script>
function toggleSection(header) {
  header.classList.toggle('collapsed');
  header.nextElementSibling.classList.toggle('hidden');
}

function getField(btn, name) {
  const card = btn.closest('.card');
  const el = card.querySelector('[data-field="' + name + '"]');
  return el ? el.value : '';
}

function parseIds(btn) {
  const card = btn.closest('.card');
  const el = card.querySelector('[data-field="item_ids"]') || card.querySelector('[data-field="recipient_ids"]');
  if (!el || !el.value.trim()) return [];
  return el.value.split(',').map(s => parseInt(s.trim())).filter(n => !isNaN(n));
}

function toggleConfirmBtn(checkbox) {
  const card = checkbox.closest('.card');
  const btn = card.querySelector('button.btn');
  btn.disabled = !checkbox.checked;
}

async function callAPI(btn, method, url, body) {
  const card = btn.closest('.card');
  const result = card.querySelector('.result');
  result.className = 'result visible loading';
  result.textContent = 'Loading...';
  btn.disabled = true;

  try {
    const opts = { method, headers: { 'Content-Type': 'application/json' } };
    if (body !== undefined) opts.body = JSON.stringify(body);
    const resp = await fetch(url, opts);
    const data = await resp.json();
    result.className = resp.ok ? 'result visible' : 'result error visible';
    result.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    result.className = 'result error visible';
    result.textContent = 'Error: ' + e.message;
  } finally {
    // Re-enable unless it's a confirm-gated button (those stay disabled until checkbox)
    const confirmRow = card.querySelector('.confirm-row');
    if (!confirmRow) btn.disabled = false;
  }
}

async function loadStatus() {
  const dot = document.getElementById('statusDot');
  const info = document.getElementById('statusInfo');
  try {
    const resp = await fetch('/api/status');
    const data = await resp.json();
    if (data.authenticated) {
      dot.className = 'status-dot green';
      const mins = Math.floor((data.expires_in || 0) / 60);
      info.textContent = 'Character ' + (data.character_id || '?') + ' — token expires in ' + mins + 'm';
    } else {
      dot.className = 'status-dot red';
      info.textContent = 'Not authenticated';
    }
  } catch (e) {
    dot.className = 'status-dot red';
    info.textContent = 'Server unreachable';
  }
}

loadStatus();
setInterval(loadStatus, 30000);
</script>
</body>
</html>"""
