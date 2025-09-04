from flask import Flask, render_template
from your_agent_file import AutoStandupAgent  # Import your agent
import os

app = Flask(__name__)

# Define the path to the summary file (adjust if needed)
SUMMARY_FILE_PATH = "latest_summary.txt"

def get_latest_summary():
    """Reads the latest summary from the saved text file."""
    try:
        with open(SUMMARY_FILE_PATH, 'r', encoding='utf-8') as f:
            return f.read()
    except FileNotFoundError:
        return "No standup summary has been generated yet."

@app.route('/')
def dashboard():
    # Get the latest summary text
    summary_text = get_latest_summary()
    # Pass the summary text to the HTML template for rendering
    return render_template('dashboard.html', summary=summary_text)

@app.route('/run-standup')
def run_standup():
    # This endpoint runs the agent and updates the file
    agent = AutoStandupAgent()
    summary_text = agent.run() # This saves to latest_summary.txt

    # Return the updated dashboard
    return render_template('dashboard.html', summary=summary_text)

if __name__ == '__main__':
    app.run(debug=True)