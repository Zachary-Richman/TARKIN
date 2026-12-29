from flask import Flask, render_template, redirect, url_for


def create_server(application):
    app = Flask(__name__)

    @app.route("/", methods=["GET"])
    def dashboard():
        scheduler = application.scheduler

        return render_template(
            "dashboard.html",
            state=scheduler.state.name,
            active_jobs=len(scheduler.active_jobs),
            pending_jobs=len(scheduler.pending_jobs),
            completed_systems=application.scheduler.completed_systems
        )

    @app.route("/start", methods=["POST"])
    def start():
        application.start()
        return redirect(url_for("dashboard"))

    @app.route("/stop", methods=["POST"])
    def stop():
        application.stop()
        return redirect(url_for("dashboard"))

    return app