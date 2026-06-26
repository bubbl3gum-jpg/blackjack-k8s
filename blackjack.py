import random
import socket
import time
import threading
import os
from flask import Flask, jsonify, request, Response

app = Flask(__name__)


active_users = {}
TIMEOUT_SECONDS = 120

def cleanup_idle_users():
    """Background thread that runs every 60 seconds to check for idle users."""
    while True:
        time.sleep(10)
        current_time = time.time()

        idle_users = [uid for uid, last_seen in active_users.items() if (current_time - last_seen) > TIMEOUT_SECONDS]

        for uid in idle_users:
            print(f"User {uid} timed out. Cleaning up session memory.", flush=True)
            del active_users[uid]
            os._exit(1)

threading.Thread(target=cleanup_idle_users, daemon=True).start()
# ---------------------------------------------

SUITS = ["♠", "♥", "♦", "♣"]
RANKS = [
    ("A", 11), ("2", 2), ("3", 3), ("4", 4), ("5", 5),
    ("6", 6), ("7", 7), ("8", 8), ("9", 9), ("10", 10),
    ("J", 10), ("Q", 10), ("K", 10)
]
RANK_VALUE = dict(RANKS)


def draw_card():
    rank, _ = random.choice(RANKS)
    suit = random.choice(SUITS)
    return f"{rank}{suit}"


def card_value(card):
    return RANK_VALUE[card[:-1]]


def hand_total(cards):
    total = sum(card_value(c) for c in cards)
    aces = sum(1 for c in cards if c.startswith("A"))
    while total > 21 and aces > 0:
        total -= 10
        aces -= 1
    return total


def parse_hand(hand_str):
    return hand_str.split(",") if hand_str else []


HTML_PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Stateless Blackjack</title>
<style>
  body {
    margin: 0;
    font-family: -apple-system, BlinkMacSystemFont, sans-serif;
    background: radial-gradient(ellipse at center, #1a6b3d 0%, #0d4023 100%);
    color: white;
    min-height: 100vh;
    padding: 20px;
  }
  .container { max-width: 700px; margin: 0 auto; }
  h1 { text-align: center; font-weight: 300; letter-spacing: 4px; margin-bottom: 8px; }
  .pod-info {
    text-align: center; font-size: 12px; opacity: 0.6;
    margin-bottom: 30px; font-family: monospace;
  }
  .area {
    background: rgba(0,0,0,0.2); border-radius: 12px;
    padding: 20px; margin-bottom: 20px;
  }
  .label {
    font-size: 14px; text-transform: uppercase;
    letter-spacing: 2px; opacity: 0.7; margin-bottom: 12px;
  }
  .cards { display: flex; gap: 10px; flex-wrap: wrap; min-height: 110px; }
  .card {
    width: 70px; height: 100px; background: white; border-radius: 8px;
    color: black; display: flex; align-items: center; justify-content: center;
    font-size: 24px; font-weight: bold; box-shadow: 0 4px 8px rgba(0,0,0,0.3);
  }
  .card.red { color: #c00; }
  .card.hidden {
    background: repeating-linear-gradient(45deg, #2a4a8c, #2a4a8c 8px, #1a3a7c 8px, #1a3a7c 16px);
    color: rgba(255,255,255,0.6);
  }
  .total { font-size: 20px; margin-top: 12px; font-weight: bold; }
  .balance-bar {
    display: flex; justify-content: space-between; align-items: center;
    background: rgba(0,0,0,0.3); padding: 15px 20px;
    border-radius: 8px; margin-bottom: 20px;
  }
  .balance-bar input {
    width: 80px; padding: 6px; border: none;
    border-radius: 4px; text-align: center; font-size: 16px;
  }
  button {
    padding: 12px 24px; font-size: 16px; font-weight: bold;
    border: none; border-radius: 6px; cursor: pointer;
    margin: 5px; text-transform: uppercase; letter-spacing: 1px;
  }
  .btn-hit { background: #d4a017; color: black; }
  .btn-stand { background: #c0392b; color: white; }
  .btn-deal { background: #27ae60; color: white; }
  button:disabled { opacity: 0.4; cursor: not-allowed; }
  .controls { text-align: center; margin-top: 20px; }
  .outcome {
    text-align: center; font-size: 28px; font-weight: bold;
    margin: 20px 0; min-height: 40px;
  }
  .outcome.WIN { color: #2ecc71; }
  .outcome.LOSE, .outcome.BUST { color: #e74c3c; }
  .outcome.PUSH { color: #f39c12; }

  /* Game over overlay */
  .overlay {
    position: fixed; top: 0; left: 0; right: 0; bottom: 0;
    background: rgba(0,0,0,0.85); display: none;
    align-items: center; justify-content: center; z-index: 100;
    animation: fadeIn 0.4s ease-out;
  }
  .overlay.show { display: flex; }
  @keyframes fadeIn { from { opacity: 0; } to { opacity: 1; } }
  .game-over-box {
    background: linear-gradient(135deg, #2c0a0a 0%, #4a0e0e 100%);
    border: 3px solid #c0392b; border-radius: 16px;
    padding: 40px 60px; text-align: center;
    box-shadow: 0 10px 50px rgba(192, 57, 43, 0.5);
    animation: slideUp 0.5s ease-out;
  }
  @keyframes slideUp {
    from { transform: translateY(30px); opacity: 0; }
    to { transform: translateY(0); opacity: 1; }
  }
  .game-over-box h2 {
    font-size: 48px; margin: 0 0 10px 0; color: #e74c3c;
    letter-spacing: 6px; font-weight: 900;
  }
  .game-over-box p {
    font-size: 18px; margin: 10px 0 30px 0; opacity: 0.9;
  }
  .btn-restart {
    background: #f39c12; color: black; font-size: 18px;
    padding: 16px 40px;
  }
  .btn-restart:hover { background: #f1c40f; }
</style>
</head>
<body>
<div class="container">
  <h1>♠ BLACKJACK ♥</h1>
  <div class="pod-info" id="podInfo">Click Deal to start</div>

  <div class="balance-bar">
    <div>Balance: $<span id="balance">500</span></div>
    <div>Bet: $<input type="number" id="bet" value="10" min="1"></div>
  </div>

  <div class="area">
    <div class="label">Dealer</div>
    <div class="cards" id="dealerCards"></div>
    <div class="total" id="dealerTotal"></div>
  </div>

  <div class="area">
    <div class="label">You</div>
    <div class="cards" id="playerCards"></div>
    <div class="total" id="playerTotal"></div>
  </div>

  <div class="outcome" id="outcome"></div>

  <div class="controls">
    <button class="btn-deal" id="dealBtn" onclick="deal()">Deal</button>
    <button class="btn-hit" id="hitBtn" onclick="hit()" disabled>Hit</button>
    <button class="btn-stand" id="standBtn" onclick="stand()" disabled>Stand</button>
  </div>
</div>

<div class="overlay" id="gameOver">
  <div class="game-over-box">
    <h2>BROKE!</h2>
    <p>You've run out of chips.<br>The house always wins... eventually.</p>
    <button class="btn-restart" onclick="restart()">Play Again</button>
  </div>
</div>

<script>
  const STARTING_BALANCE = 500;
  let state = { playerHand: [], dealerCard: null };

  // --- NEW: Generate a Unique User ID for the professor's tracking ---
  let userId = localStorage.getItem('bj_userid');
  if (!userId) {
    userId = 'user-' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('bj_userid', userId);
  }
  // -------------------------------------------------------------------

  const saved = localStorage.getItem('bj_balance');
  if (saved) document.getElementById('balance').textContent = saved;

  // Check if returning player is already broke
  if (getBalance() <= 0) showGameOver();

  function renderCard(card, hidden=false) {
    if (hidden) return '<div class="card hidden">?</div>';
    const suit = card.slice(-1);
    const isRed = suit === '\\u2665' || suit === '\\u2666';
    return `<div class="card ${isRed ? 'red' : ''}">${card}</div>`;
  }

  function getBalance() { return parseInt(document.getElementById('balance').textContent); }
  function setBalance(v) {
    document.getElementById('balance').textContent = v;
    localStorage.setItem('bj_balance', v);
    if (v <= 0) {
      setTimeout(showGameOver, 800); // Pause briefly so player sees the final result
    }
  }
  function getBet() { return parseInt(document.getElementById('bet').value); }

  function showGameOver() {
    document.getElementById('gameOver').classList.add('show');
    document.getElementById('dealBtn').disabled = true;
    document.getElementById('hitBtn').disabled = true;
    document.getElementById('standBtn').disabled = true;
  }

  function restart() {
    localStorage.removeItem('bj_balance');
    document.getElementById('balance').textContent = STARTING_BALANCE;
    document.getElementById('bet').value = 10;
    document.getElementById('playerCards').innerHTML = '';
    document.getElementById('dealerCards').innerHTML = '';
    document.getElementById('playerTotal').textContent = '';
    document.getElementById('dealerTotal').textContent = '';
    document.getElementById('outcome').textContent = '';
    document.getElementById('outcome').className = 'outcome';
    document.getElementById('gameOver').classList.remove('show');
    document.getElementById('dealBtn').disabled = false;
    document.getElementById('podInfo').textContent = 'Fresh start — click Deal';
  }

  async function deal() {
    const bet = getBet();
    const balance = getBalance();
    if (bet > balance) { alert("Bet exceeds balance!"); return; }
    if (bet < 1) { alert("Bet must be at least $1"); return; }

    document.getElementById('outcome').textContent = '';
    document.getElementById('outcome').className = 'outcome';
    document.getElementById('dealerTotal').textContent = '';

    const res = await fetch(`/api/deal?balance=${balance}&bet=${bet}&user_id=${userId}`, {credentials: 'same-origin'});
    const data = await res.json();
    document.getElementById('podInfo').textContent = 'Served by pod: ' + data.processed_by_table;

    state.playerHand = data.player_hand;
    state.dealerCard = data.dealer_showing;

    document.getElementById('playerCards').innerHTML = data.player_hand.map(c => renderCard(c)).join('');
    document.getElementById('playerTotal').textContent = 'Total: ' + data.player_total;
    document.getElementById('dealerCards').innerHTML = renderCard(data.dealer_showing) + renderCard(null, true);

    document.getElementById('hitBtn').disabled = false;
    document.getElementById('standBtn').disabled = false;
    document.getElementById('dealBtn').disabled = true;

    if (data.player_total === 21) stand();
  }

  async function hit() {
    const hand = state.playerHand.join(',');
    const res = await fetch(`/api/hit?hand=${encodeURIComponent(hand)}&dealer=${encodeURIComponent(state.dealerCard)}&balance=${getBalance()}&bet=${getBet()}&user_id=${userId}`, {credentials: 'same-origin'});
    const data = await res.json();
    document.getElementById('podInfo').textContent = 'Served by pod: ' + data.processed_by_table;

    state.playerHand = data.player_hand;
    document.getElementById('playerCards').innerHTML = data.player_hand.map(c => renderCard(c)).join('');
    document.getElementById('playerTotal').textContent = 'Total: ' + data.player_total;

    if (data.status === 'BUST') {
      setBalance(data.balance);
      endRound('BUST');
    } else if (data.player_total === 21) {
      stand();
    }
  }

  async function stand() {
    const hand = state.playerHand.join(',');
    const res = await fetch(`/api/stand?hand=${encodeURIComponent(hand)}&dealer=${encodeURIComponent(state.dealerCard)}&balance=${getBalance()}&bet=${getBet()}&user_id=${userId}`, {credentials: 'same-origin'});
    const data = await res.json();
    document.getElementById('podInfo').textContent = 'Served by pod: ' + data.processed_by_table;

    document.getElementById('dealerCards').innerHTML = data.dealer_hand.map(c => renderCard(c)).join('');
    document.getElementById('dealerTotal').textContent = 'Total: ' + data.dealer_total;
    setBalance(data.new_balance);
    endRound(data.outcome);
  }

  function endRound(outcome) {
    document.getElementById('hitBtn').disabled = true;
    document.getElementById('standBtn').disabled = true;
    document.getElementById('dealBtn').disabled = false;
    const out = document.getElementById('outcome');
    out.textContent = outcome === 'WIN' ? '✓ YOU WIN!' :
                      outcome === 'LOSE' ? '✗ YOU LOSE' :
                      outcome === 'BUST' ? '✗ BUST!' : '— PUSH —';
    out.className = 'outcome ' + outcome;
  }
</script>
</body>
</html>
"""


@app.route("/")
def home():
    return Response(HTML_PAGE, mimetype="text/html")


@app.route("/api/deal")
def api_deal():
    # Record the timestamp for this specific user
    user_id = request.args.get("user_id", "unknown")
    
    # Pod Isolation Lock
    if len(active_users) > 0 and user_id not in active_users:
        return jsonify({"error": "This pod is currently occupied by another player."}), 403

    active_users[user_id] = time.time()

    balance = int(request.args.get("balance", 500))
    bet = int(request.args.get("bet", 10))
    player_hand = [draw_card(), draw_card()]
    dealer_card = draw_card()
    return jsonify({
        "player_hand": player_hand,
        "player_total": hand_total(player_hand),
        "dealer_showing": dealer_card,
        "balance": balance,
        "bet": bet,
        "processed_by_table": socket.gethostname(),
    })


@app.route("/api/hit")
def api_hit():
    # Record the timestamp for this specific user
    user_id = request.args.get("user_id", "unknown")

    # Pod Isolation Lock
    if len(active_users) > 0 and user_id not in active_users:
        return jsonify({"error": "This pod is currently occupied by another player."}), 403

    active_users[user_id] = time.time()

    balance = int(request.args.get("balance", 500))
    bet = int(request.args.get("bet", 10))
    player_hand = parse_hand(request.args.get("hand", ""))
    dealer_card = request.args.get("dealer", "")
    if not player_hand or not dealer_card:
        return jsonify({"error": "Missing hand/dealer"}), 400
    player_hand.append(draw_card())
    total = hand_total(player_hand)
    status = "BUST" if total > 21 else "OK"
    new_balance = balance - bet if total > 21 else balance
    return jsonify({
        "player_hand": player_hand,
        "player_total": total,
        "status": status,
        "balance": new_balance,
        "processed_by_table": socket.gethostname(),
    })


@app.route("/api/stand")
def api_stand():
    # Record the timestamp for this specific user
    user_id = request.args.get("user_id", "unknown")

    # Pod Isolation Lock
    if len(active_users) > 0 and user_id not in active_users:
        return jsonify({"error": "This pod is currently occupied by another player."}), 403

    active_users[user_id] = time.time()

    balance = int(request.args.get("balance", 500))
    bet = int(request.args.get("bet", 10))
    player_hand = parse_hand(request.args.get("hand", ""))
    dealer_card = request.args.get("dealer", "")
    if not player_hand or not dealer_card:
        return jsonify({"error": "Missing hand/dealer"}), 400
    dealer_hand = [dealer_card, draw_card()]
    while hand_total(dealer_hand) < 17:
        dealer_hand.append(draw_card())
    player_total = hand_total(player_hand)
    dealer_total = hand_total(dealer_hand)
    if player_total > 21:
        outcome, new_balance = "BUST", balance - bet
    elif dealer_total > 21 or player_total > dealer_total:
        outcome, new_balance = "WIN", balance + bet
    elif player_total < dealer_total:
        outcome, new_balance = "LOSE", balance - bet
    else:
        outcome, new_balance = "PUSH", balance
    return jsonify({
        "player_hand": player_hand,
        "player_total": player_total,
        "dealer_hand": dealer_hand,
        "dealer_total": dealer_total,
        "outcome": outcome,
        "previous_balance": balance,
        "new_balance": new_balance,
        "processed_by_table": socket.gethostname(),
    })


@app.route("/play")
def play_round():
    """Kept for the K8s curl-loop load-balancing demo."""
    balance = int(request.args.get("balance", 500))
    bet = int(request.args.get("bet", 10))
    player_hand = [draw_card(), draw_card()]
    dealer_hand = [draw_card(), draw_card()]
    while hand_total(dealer_hand) < 17:
        dealer_hand.append(draw_card())
    player_total = hand_total(player_hand)
    dealer_total = hand_total(dealer_hand)
    if player_total > 21:
        outcome, new_balance = "BUST", balance - bet
    elif dealer_total > 21 or player_total > dealer_total:
        outcome, new_balance = "WIN", balance + bet
    elif player_total < dealer_total:
        outcome, new_balance = "LOSE", balance - bet
    else:
        outcome, new_balance = "PUSH", balance
    return jsonify({
        "game": "Quick Blackjack",
        "player_hand": player_hand,
        "player_total": player_total,
        "dealer_hand": dealer_hand,
        "dealer_total": dealer_total,
        "outcome": outcome,
        "bet": bet,
        "previous_balance": balance,
        "new_balance": new_balance,
        "processed_by_table": socket.gethostname(),
    })


@app.route("/health")
def health():
    return jsonify({"status": "healthy"}), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
