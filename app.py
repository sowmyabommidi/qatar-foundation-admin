import logging
from flask import Flask
from flask_login import LoginManager

from config import Config
from models import db, Admin

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s  %(levelname)-8s  %(name)s - %(message)s',
)
logger = logging.getLogger(__name__)


def create_app(config_class=Config):
    app = Flask(
        __name__,
        template_folder='templates',
        static_folder='static',
    )
    app.config.from_object(config_class)

    # ---- Extensions ----
    db.init_app(app)

    login_manager = LoginManager()
    login_manager.init_app(app)
    login_manager.login_view = None  # API returns 401 instead of redirect

    @login_manager.unauthorized_handler
    def unauthorized():
        from flask import jsonify
        return jsonify({'status': 'error', 'message': 'Authentication required.'}), 401

    @login_manager.user_loader
    def load_user(user_id):
        return Admin.query.get(int(user_id))

    # ---- Blueprints ----
    from routes import bp
    app.register_blueprint(bp)

    # ---- DB init ----
    with app.app_context():
        db.create_all()
        logger.info('Database tables created / verified.')

    return app


if __name__ == '__main__':
    app = create_app()
    logger.info('Starting Qatar Foundation Admin Portal on http://localhost:5000')
    app.run(debug=True, host='0.0.0.0', port=5000)
