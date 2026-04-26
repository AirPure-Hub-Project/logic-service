from flask import Flask, request, jsonify
app = Flask(__name__)

@app.route('/process', methods=['POST'])
def process_data():
    data = request.json
    aqi = (data.get('pm25', 0) * 0.5) + (data.get('co2', 0) * 0.01)
    return jsonify({"aqi": aqi, "status": "processed"})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)