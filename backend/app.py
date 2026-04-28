from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from datetime import datetime
import os
from dotenv import load_dotenv

from prometheus_flask_exporter import PrometheusMetrics
from prometheus_client import Counter, Histogram

from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor

load_dotenv()

app = Flask(__name__)
CORS(app)

metrics = PrometheusMetrics(app)

todos_created_total = Counter(
    'todos_created_total',
    'Total number of todos created'
)
todos_deleted_total = Counter(
    'todos_deleted_total',
    'Total number of todos deleted'
)
todos_completed_total = Counter(
    'todos_completed_total',
    'Total number of todos marked as completed'
)

def setup_tracing():
    otlp_endpoint = os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT')
    if not otlp_endpoint:
        return

    provider = TracerProvider()
    exporter = OTLPSpanExporter(endpoint=f"{otlp_endpoint}/v1/traces")
    provider.add_span_processor(BatchSpanProcessor(exporter))
    trace.set_tracer_provider(provider)
    FlaskInstrumentor().instrument_app(app)

setup_tracing()

app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


class Todo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(200), nullable=False)
    completed = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'completed': self.completed,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

def init_db():
    with app.app_context():
        try:
            SQLAlchemyInstrumentor().instrument(engine=db.engine)
            db.create_all()
            print("Таблицы успешно созданы")
        except Exception as e:
            print(f"Ошибка при создании таблиц: {e}")

init_db()


@app.route('/api/todos', methods=['GET'])
def get_todos():
    todos = db.session.query(Todo).order_by(Todo.created_at.desc()).all()
    return jsonify([todo.to_dict() for todo in todos])

@app.route('/api/todos', methods=['POST'])
def create_todo():
    try:
        data = request.get_json()
        if not data or not data.get('title'):
            return jsonify({'error': 'Title is required'}), 400

        todo = Todo(title=data['title'])
        db.session.add(todo)
        db.session.commit()
        todos_created_total.inc()   # ← бизнес-метрика
        return jsonify(todo.to_dict()), 201
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@app.route('/api/todos/<int:id>', methods=['PUT'])
def update_todo(id):
    try:
        todo = db.session.get(Todo, id)
        if not todo:
            return jsonify({'error': 'Todo not found'}), 404

        data = request.get_json()
        if 'title' in data:
            todo.title = data['title']
        if 'completed' in data:
            todo.completed = data['completed']
            if data['completed']:
                todos_completed_total.inc()   # ← бизнес-метрика

        db.session.commit()
        return jsonify(todo.to_dict())
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/todos/<int:id>', methods=['DELETE'])
def delete_todo(id):
    try:
        todo = db.session.get(Todo, id)
        if not todo:
            return jsonify({'error': 'Todo not found'}), 404

        db.session.delete(todo)
        db.session.commit()
        todos_deleted_total.inc()   # ← бизнес-метрика
        return jsonify({'message': 'Todo deleted'})
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': str(e)}), 500

@app.route('/api/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy'}), 200

if __name__ == '__main__':
    port = int(os.getenv('FLASK_PORT', 5000))
    app.run(debug=True, host='0.0.0.0', port=port)