from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin
from datetime import datetime

db = SQLAlchemy()

class Usuario(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    nome = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(100), unique=True, nullable=False)
    senha = db.Column(db.String(200), nullable=False)
    cpf = db.Column(db.String(14), unique=True, nullable=False)
    plataforma = db.Column(db.String(50), nullable=False)
    autorizado = db.Column(db.Boolean, default=False)
    is_gestor = db.Column(db.Boolean, default=False)
    data_cadastro = db.Column(db.DateTime, default=datetime.utcnow)
    protocolos = db.relationship('Protocolo', backref='usuario', lazy=True)

class Protocolo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    numero = db.Column(db.String(50), unique=True, nullable=False)
    cpf = db.Column(db.String(14), nullable=False)
    nf = db.Column(db.String(50), nullable=False)
    nome = db.Column(db.String(100), nullable=False)
    data = db.Column(db.DateTime, default=datetime.utcnow)
    problema = db.Column(db.Text, nullable=False)
    usuario_id = db.Column(db.Integer, db.ForeignKey('usuario.id'), nullable=False)
    plataforma = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(30), nullable=False)