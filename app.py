"""
Horizon Artificiel — Flask + WebSocket
Madgwick AHRS | PhysicsToolbox → Python → Browser
"""

import math
import threading
import time
import requests
from flask import Flask, render_template
from flask_sock import Sock
import json

app = Flask(__name__)
sock = Sock(app)

# ── CONFIG ────────────────────────────────────────────────────
PHONE_URL = "http://192.168.1.118:8080/get?accX&accY&accZ&gyrX&gyrY&gyrZ"
BETA      = 0.04    # gain Madgwick
DT        = 0.02    # 50 Hz
DEAD      = 0.8     # dead zone degrés
N_CALIB   = 40

# ── STATE GLOBAL ─────────────────────────────────────────────
state = {
    "roll": 0.0,
    "pitch": 0.0,
    "status": "calibrating",
    "q": [1.0, 0.0, 0.0, 0.0],
    "roll_offset": 0.0,
    "pitch_offset": 0.0,
}
clients = []
clients_lock = threading.Lock()


# ── MADGWICK ──────────────────────────────────────────────────
def madgwick_update(q, gx, gy, gz, ax, ay, az, beta, dt):
    n = math.sqrt(ax**2 + ay**2 + az**2)
    if n == 0:
        return q
    ax, ay, az = ax/n, ay/n, az/n

    q1, q2, q3, q4 = q

    f1 = 2*(q2*q4 - q1*q3) - ax
    f2 = 2*(q1*q2 + q3*q4) - ay
    f3 = 2*(0.5 - q2**2 - q3**2) - az

    # Jacobien
    J = [
        [-2*q3,  2*q4, -2*q1,  2*q2],
        [ 2*q2,  2*q1,  2*q4,  2*q3],
        [ 0,    -4*q2, -4*q3,  0   ],
    ]

    step = [
        J[0][0]*f1 + J[1][0]*f2 + J[2][0]*f3,
        J[0][1]*f1 + J[1][1]*f2 + J[2][1]*f3,
        J[0][2]*f1 + J[1][2]*f2 + J[2][2]*f3,
        J[0][3]*f1 + J[1][3]*f2 + J[2][3]*f3,
    ]
    ns = math.sqrt(sum(x**2 for x in step))
    if ns > 0:
        step = [x/ns for x in step]

    qdot = [
        0.5 * (-q2*gx - q3*gy - q4*gz),
        0.5 * ( q1*gx + q3*gz - q4*gy),
        0.5 * ( q1*gy - q2*gz + q4*gx),
        0.5 * ( q1*gz + q2*gy - q3*gx),
    ]

    q = [q[i] + (qdot[i] - beta*step[i]) * dt for i in range(4)]
    nq = math.sqrt(sum(x**2 for x in q))
    return [x/nq for x in q]


def quat_to_euler(q):
    q1, q2, q3, q4 = q
    roll  = math.degrees(math.atan2(2*(q1*q2 + q3*q4), 1 - 2*(q2**2 + q3**2)))
    pitch = math.degrees(math.asin(max(-1, min(1, 2*(q1*q3 - q4*q2)))))
    return roll, pitch


# ── THREAD IMU ────────────────────────────────────────────────
def imu_loop():
    global state

    # calibration
    print(">>> Calibration...")
    rs, ps, count = 0, 0, 0
    for _ in range(N_CALIB):
        try:
            r = requests.get(PHONE_URL, timeout=2).json()
            ax = r["buffer"]["accX"]["buffer"][-1]
            ay = r["buffer"]["accY"]["buffer"][-1]
            az = r["buffer"]["accZ"]["buffer"][-1]
            rs += math.degrees(math.atan2(ay, az))
            ps += math.degrees(math.atan2(-ax, math.sqrt(ay**2 + az**2)))
            count += 1
        except:
            pass
        time.sleep(DT)

    if count > 0:
        state["roll_offset"]  = rs / count
        state["pitch_offset"] = ps / count
    state["status"] = "running"
    print(f">>> Calibration OK — roll_offset={state['roll_offset']:.2f}°  pitch_offset={state['pitch_offset']:.2f}°")

    # boucle principale
    while True:
        t0 = time.time()
        try:
            r = requests.get(PHONE_URL, timeout=2).json()
            buf = r["buffer"]
            ax = buf["accX"]["buffer"][-1]
            ay = buf["accY"]["buffer"][-1]
            az = buf["accZ"]["buffer"][-1]
            gx = buf["gyrX"]["buffer"][-1]
            gy = buf["gyrY"]["buffer"][-1]
            gz = buf["gyrZ"]["buffer"][-1]

            state["q"] = madgwick_update(state["q"], gx, gy, gz, ax, ay, az, BETA, DT)
            roll, pitch = quat_to_euler(state["q"])

            rd = roll  - state["roll_offset"]
            pd = pitch - state["pitch_offset"]
            if abs(rd) < DEAD: rd = 0
            if abs(pd) < DEAD: pd = 0

            state["roll"]  = round(rd, 1)
            state["pitch"] = round(pd, 1)

            msg = json.dumps({"roll": state["roll"], "pitch": state["pitch"]})
            with clients_lock:
                dead = []
                for ws in clients:
                    try:
                        ws.send(msg)
                    except:
                        dead.append(ws)
                for ws in dead:
                    clients.remove(ws)

        except Exception as e:
            print(f"IMU error: {e}")

        elapsed = time.time() - t0
        if elapsed < DT:
            time.sleep(DT - elapsed)


# ── ROUTES ────────────────────────────────────────────────────
@app.route("/")
def index():
    return render_template("index.html")

@sock.route("/ws")
def websocket(ws):
    with clients_lock:
        clients.append(ws)
    try:
        while True:
            ws.receive(timeout=60)
    except:
        pass
    finally:
        with clients_lock:
            if ws in clients:
                clients.remove(ws)


# ── MAIN ──────────────────────────────────────────────────────
if __name__ == "__main__":
    t = threading.Thread(target=imu_loop, daemon=True)
    t.start()
    print(">>> Serveur sur http://0.0.0.0:5000")
    app.run(host="0.0.0.0", port=5000, debug=False)
