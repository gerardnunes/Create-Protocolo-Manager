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
gestao_bp = Blueprint(
    'gestao',
    __name__,
    url_prefix='/gestao'
)
@gestao_bp.route('/painel')
@login_required
def painel_gestao():
    if not current_user.is_gestor:
        return redirect(url_for('index'))

    search = request.args.get('q', '').strip()
    plataforma = request.args.get('plataforma', '').strip()

    query = Protocolo.query

    # 🔍 BUSCA
    if search:
        query = query.filter(
            or_(
                Protocolo.numero.ilike(f"%{search}%"),
                Protocolo.cpf.ilike(f"%{search}%"),
                Protocolo.nf.ilike(f"%{search}%"),
                Protocolo.nome.ilike(f"%{search}%"),
            )
        )

    # 🎯 FILTRO POR PLATAFORMA
    if plataforma:
        query = query.filter(
            Protocolo.plataforma.ilike(f"%{plataforma}%"))

    # ✅ LIMITA A 20
    protocolos = (
        query
        .order_by(Protocolo.data.desc())
        .limit(20)
        .all()
    )

    total_protocolos = query.count()

    return render_template(
        'painel_gestao.html',
        protocolos=protocolos,
        total_protocolos=total_protocolos,
        search=search,
        plataforma=plataforma
    )

@gestao_bp.route('/desempenho_usuarios')
@login_required
def desempenho_usuarios():
    if not current_user.is_gestor:
        return redirect(url_for('index'))

    # Total de protocolos
    total_protocolos = Protocolo.query.count()
    query = Protocolo.query
    protocolos = db.session.query(Protocolo.data).all()

    protocolos20 = (
        query
        .order_by(Protocolo.data.desc())
        .limit(20)
        .all()
    )

    # Média diária
    dias_distintos = db.session.query(func.count(func.distinct(func.date(Protocolo.data)))).scalar()
    media_diaria = total_protocolos / dias_distintos if dias_distintos else 0

    # Plataformas
    plataformas = [p[0] for p in db.session.query(Protocolo.plataforma).distinct().all()]

    # Usuários ativos
    usuarios_ativos = db.session.query(func.count(func.distinct(Protocolo.usuario_id))).scalar()

    # Protocolos por dia
    por_dia_qs = db.session.query(func.date(Protocolo.data), func.count(Protocolo.id))\
                    .group_by(func.date(Protocolo.data))\
                    .all()

    por_dia = {}
    for protocolo in protocolos:
        dia = protocolo.data.date()
        por_dia[dia] = por_dia.get(dia, 0) + 1

    # Top 3 dias
    top_dias = sorted(por_dia.items(), key=lambda x: x[1], reverse=True)[:3]

    # Ranking Top 10 usuários
    top_usuarios = db.session.query(Protocolo.usuario_id, func.count(Protocolo.id))\
                     .group_by(Protocolo.usuario_id)\
                     .order_by(func.count(Protocolo.id).desc())\
                     .limit(10).all()

    # Usuário mais ativo e menos ativos
    if top_usuarios:
        mais_protocolos = (top_usuarios[0][0], top_usuarios[0][1])
        menos_protocolos = [u[0] for u in top_usuarios[-3:]]  # últimos 3
    else:
        mais_protocolos = ("-", 0)
        menos_protocolos = []

    # Problema mais recorrente
    problema_qs = db.session.query(Protocolo.problema, func.count(Protocolo.id))\
                    .group_by(Protocolo.problema)\
                    .order_by(func.count(Protocolo.id).desc())\
                    .first()
    if problema_qs:
        problema_mais_recorrente = (problema_qs[0], problema_qs[1])
    else:
        problema_mais_recorrente = ("-", 0)

    # Hora mais movimentada
    hora_qs = db.session.query(func.strftime('%H', Protocolo.data), func.count(Protocolo.id))\
                .group_by(func.strftime('%H', Protocolo.data))\
                .order_by(func.count(Protocolo.id).desc())\
                .first()
    if hora_qs:
        mais_corrido = (hora_qs[0], hora_qs[1])
    else:
        mais_corrido = ("-", 0)

    # Todos os protocolos
    protocolos = Protocolo.query.order_by(Protocolo.data.desc()).all()

    return render_template(
        'controleP.html',
        protocolos20=protocolos20,
        total_protocolos=total_protocolos,
        media_diaria=media_diaria,
        plataformas=plataformas,
        usuarios_ativos=usuarios_ativos,
        por_dia=por_dia.items(),
        top_dias=top_dias,
        top_usuarios=top_usuarios,
        mais_protocolos=mais_protocolos,
        menos_protocolos=menos_protocolos,
        problema_mais_recorrente=problema_mais_recorrente,
        mais_corrido=mais_corrido,
        protocolos=protocolos
    )

@gestao_bp.route('/autorizar_usuarios')
@login_required
def autorizar_usuarios():
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    
    usuarios = Usuario.query.filter_by(is_gestor=False).all()
    return render_template('autorizar_usuarios.html', usuarios=usuarios)

# Rota para autorizar um usuário específico
@gestao_bp.route('/autorizar/<int:user_id>')
@login_required
def autorizar_usuario(user_id):
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    
    usuario = Usuario.query.get(user_id)
    if usuario:
        usuario.autorizado = True
        db.session.commit()
        flash(f'Usuário {usuario.email} autorizado!', 'success')
    
    return redirect(url_for('gestao.autorizar_usuarios'))
# Excluir um protocolo específico
@gestao_bp.route('/excluir_protocolo/<int:protocolo_id>')
@login_required
def excluir_protocolo(protocolo_id):
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    
    protocolo = Protocolo.query.get(protocolo_id)
    if protocolo:
        db.session.delete(protocolo)
        db.session.commit()
        flash('Protocolo excluído!', 'success')
    
    return redirect(url_for('gestao.painel_gestao'))  # Atualizado para blueprint

# Excluir todos os protocolos e gerar Excel de backup
@gestao_bp.route('/excluir_tudo', methods=['POST'])
@login_required
def excluir_tudo():
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    
    protocolos = Protocolo.query.all()
    data = []
    for p in protocolos:
        data.append({
            'Protocolo': p.numero,
            'CPF': p.cpf,
            'NF': p.nf,
            'Nome': p.nome,
            'Plataforma': p.plataforma,
            'Data': p.data.strftime('%d/%m/%Y %H:%M')
        })

    # Criar DataFrame
    df = pd.DataFrame(data)

    # Criar Excel em memória
    output = BytesIO()
    df.to_excel(output, index=False, engine='openpyxl')
    output.seek(0)

    # Deletar todos os protocolos de forma segura
    if protocolos:
        for protocolo in protocolos:
            db.session.delete(protocolo)
        db.session.commit()
        flash('Banco excluído e backup gerado!', 'success')
    
    return send_file(
        output,
        as_attachment=True,
        download_name='backup_protocolos.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )

#---rota de export--- 
@gestao_bp.route('/exportar_tudo', methods=['POST'])
@login_required
def exportar_tudo():
    if not current_user.is_gestor:
        return redirect(url_for('index'))
    protocolos = Protocolo.query.all()
    data = []

    for p in protocolos:
        data.append({
            'Protocolo': p.numero,
            'CPF': p.cpf,
            'NF': p.nf,
            'Nome': p.nome,
            'Plataforma': p.plataforma,
            'Data': p.data.strftime('%d/%m/%Y %H:%M')
        })

    df = pd.DataFrame(data)

    # Criar Excel em memória
    output = BytesIO()
    df.to_excel(output, index=False, engine='openpyxl')
    output.seek(0)

    return send_file(
        output,
        as_attachment=True,
        download_name='backup.xlsx',
        mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


