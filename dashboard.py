from flask import Flask, render_template
import os

app = Flask(__name__)

SUMMARY_PATH = "latest_summary.txt"

def read_summary():
    if os.path.exists(SUMMARY_PATH):
        with open(SUMMARY_PATH, "r", encoding="utf-8") as f:
            return f.read()
    return "No summary available yet."

@app.route("/")
def index():
    summary = read_summary()
    return render_template("dashboard.html", summary=summary)

if __name__ == "__main__":
    app.run(debug=True)