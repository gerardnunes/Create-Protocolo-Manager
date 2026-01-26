from flask import Blueprint, render_template, redirect, url_for, flash, send_file, request
from flask_login import login_required, current_user
from io import BytesIO
import pandas as pd
from collections import Counter
from sqlalchemy import or_
from models import Protocolo
from models import db
from sqlalchemy import func
from models import Usuario
from datetime import datetime

import hashlib
usuario_bp = Blueprint(
    'user',
    __name__,
    url_prefix='/usuario'
)

def gerar_protocolo(nf, cpf, data):
    """Gera número de protocolo único"""
    dados = f"{nf}{cpf}{data.strftime('%Y%m%d%H%M%S')}"
    hash_obj = hashlib.md5(dados.encode())
    return hash_obj.hexdigest()[:10].upper()

@usuario_bp.route('/painel_usuario')
@login_required
def painel_usuario():
    if current_user.is_gestor:
        return redirect(url_for('painel_gestao'))
    
    if not current_user.autorizado:
        flash('Aguarde autorização da gestão!', 'warning')
        return redirect(url_for('logout'))
    
    nf = request.args.get('nf', ''). strip()
    nome = request.args.get('nome', '').strip()

    plataforma = current_user.plataforma

    query = Protocolo.query.filter_by(
        usuario_id=current_user.id,
        plataforma=plataforma
    )
    if nf:
        query = query.filter(Protocolo.nf.ilike(f'%{nf}%'))
    
    if nome:
        query = query.filter(Protocolo.nome.ilike(f'%{nome}%'))
    
    if plataforma:
        query = query.filter(Protocolo.plataforma == plataforma)
    protocolos = query.order_by(Protocolo.data.desc()).all()

    return render_template('painel_usuario.html', protocolos=protocolos)


@usuario_bp.route('/criar_protocolo', methods=['GET', 'POST'])
@login_required
def criar_protocolo():
    if current_user.is_gestor or not current_user.autorizado:
        return redirect(url_for('index'))
    
    if request.method == 'POST':
        nf = request.form['nf']
        nome = request.form['nome']
        problema = request.form['problema']
        cpf = request.form['cpf']
        status = "Pendente"
        protocolo_numero = gerar_protocolo(nf, cpf, datetime.utcnow())
        
        novo_protocolo = Protocolo(
            status=status,
            numero=protocolo_numero,
            cpf=cpf,
            nf=nf,
            nome=nome,
            problema=problema,
            usuario_id=current_user.id,
            plataforma=current_user.plataforma
        )
        
        db.session.add(novo_protocolo)
        db.session.commit()
        
        flash(f'Protocolo criado! Número: {protocolo_numero}', 'success')
        return redirect(url_for('user.painel_usuario'))
    
    return render_template('criar_protocolo.html')

@usuario_bp.route('/ver_protocolo/<int:protocolo_id>')
def ver_protocolo_u(protocolo_id):
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    
    protocolo = Protocolo.query.get(protocolo_id)
    
    return redirect(url_for('vizu_proto.html', protocolo=protocolo))

