const mqtt = require('mqtt');
const WebSocket = require('ws');
const http = require('http');
const fs = require('fs');
const path = require('path');

// Configuration
const args = process.argv.slice(2);
const nameArgIndex = args.findIndex((arg) => arg === '--name');
const cliTargetName = nameArgIndex >= 0 ? args[nameArgIndex + 1] : null;

const MQTT_BROKER = process.env.MQTT_BROKER || 'mqtt://157.173.101.159';
const PRIVATE_NAMESPACE = process.env.MQTT_NAMESPACE || 'facelock/love213';
const MQTT_TOPIC_VS = process.env.MQTT_TOPIC || `${PRIVATE_NAMESPACE}/dashboard/movement`;
const TARGET_NAME = process.env.TARGET_NAME || cliTargetName || null;
const WS_PORT = Number(process.env.WS_PORT || 9002);
const HTTP_PORT = Number(process.env.HTTP_PORT || process.env.PORT || 9313);

// --- MQTT Client ---
console.log(`Connecting to MQTT Broker: ${MQTT_BROKER}...`);
if (TARGET_NAME) {
    console.log(`Filtering dashboard updates for target: ${TARGET_NAME}`);
}
const mqttClient = mqtt.connect(MQTT_BROKER);

mqttClient.on('connect', () => {
    console.log(`Connected to MQTT Broker.`);
    mqttClient.subscribe(MQTT_TOPIC_VS, (err) => {
        if (!err) {
            console.log(`Subscribed to topic: ${MQTT_TOPIC_VS}`);
        } else {
            console.error('MQTT Subscription Error:', err);
        }
    });
});

mqttClient.on('error', (err) => {
    console.error('MQTT Connection Error:', err);
});

mqttClient.on('offline', () => {
    console.warn('MQTT Client is offline');
});

mqttClient.on('message', (topic, message) => {
    const msgString = message.toString();
    console.log(`MQTT IN [${topic}]: ${msgString}`);

    if (TARGET_NAME) {
        try {
            const data = JSON.parse(msgString);
            if (data.target && data.target.toLowerCase() !== TARGET_NAME.toLowerCase()) {
                console.log(`Ignored MQTT message for target '${data.target}' while tracking '${TARGET_NAME}'`);
                return;
            }
        } catch (err) {
            console.warn('Could not parse MQTT message for filtering:', err.message);
        }
    }

    // Broadcast to all WS clients
    broadcast(msgString);
});

// --- WebSocket Server ---
const wss = new WebSocket.Server({ port: WS_PORT });

console.log(`WebSocket Server started on port ${WS_PORT}`);

wss.on('connection', (ws) => {
    console.log('New WebSocket Client connected');

    // Send initial status
    ws.send(JSON.stringify({
        type: 'STATUS',
        message: TARGET_NAME
            ? `Connected to Vision Backend for ${TARGET_NAME}`
            : 'Connected to Vision Backend'
    }));

    ws.on('close', () => {
        console.log('Client disconnected');
    });
});

function broadcast(data) {
    wss.clients.forEach((client) => {
        if (client.readyState === WebSocket.OPEN) {
            client.send(data);
        }
    });
}

// --- HTTP Server for Dashboard ---
const server = http.createServer((req, res) => {
    if (req.url === '/' || req.url === '/index.html') {
        fs.readFile(path.join(__dirname, '../dashboard/index.html'), (err, data) => {
            if (err) {
                res.writeHead(500);
                res.end('Error loading dashboard');
                return;
            }
            res.writeHead(200, { 'Content-Type': 'text/html' });
            res.end(data);
        });
    } else {
        res.writeHead(404);
        res.end('Not Found');
    }
});

server.listen(HTTP_PORT, () => {
    console.log(`HTTP Dashboard running on http://localhost:${HTTP_PORT}`);
});
