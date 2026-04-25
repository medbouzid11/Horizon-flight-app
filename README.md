# Horizon Artificiel — Flask WebSocket
## Madgwick AHRS | PhysicsToolbox → Python → Browser (mobile + PC)

## Structure
```
horizon_app/
├── app.py              ← serveur Flask + filtre Madgwick
├── requirements.txt
└── templates/
    └── index.html      ← cockpit web responsive
```

## Installation
```bash
pip install -r requirements.txt
```

## Configuration
Dans app.py, ligne 15 :
```python
PHONE_URL = "http://TON_IP:8080/get?accX&accY&accZ&gyrX&gyrY&gyrZ"
```
Remplace TON_IP par l'IP de ton téléphone (ex: 192.168.1.118)

## Lancement
```bash
python app.py
```

## Accès
- PC (même réseau) :  http://localhost:5000
- Mobile/Tablette :   http://TON_IP_PC:5000
  (TON_IP_PC = IP de ton PC sur le réseau local, ex: 192.168.1.50)

## Réglages Madgwick (app.py)
- BETA = 0.01  → très stable, réponse lente
- BETA = 0.04  → équilibre optimal (défaut)
- BETA = 0.10  → réactif, légères vibrations
- DEAD = 0.8   → dead zone en degrés (anti-tremblement)
