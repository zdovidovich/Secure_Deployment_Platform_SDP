import os

from flask import Flask, redirect, session, jsonify

from libs.rate_limit import limiter
from routes import api_bp, web_bp
from swagger import swagger_bp

app = Flask(__name__)
app.secret_key = os.getenv("SDP_SECRET_KEY", os.urandom(24).hex())

# Инициализация лимитера с привязкой к приложению
limiter.init_app(app)

app.register_blueprint(web_bp)
app.register_blueprint(api_bp)
app.register_blueprint(swagger_bp)


@app.route("/")
def index():
    if os.getenv("SDP_API_KEY") and not session.get("authenticated"):
        return redirect("/deploy/login")
    return redirect("/deploy/", 301)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
