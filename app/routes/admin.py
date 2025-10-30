from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.database import db, User, Patient, Professional, Appointment, MedicalRecord, Prescription, AuditLog
from datetime import datetime, timedelta
from sqlalchemy import func, and_, or_

admin_bp = Blueprint('admin', __name__)

def require_admin():
    """Decorator para verificar se o usuário é admin"""
    def decorator(f):
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            
            if not user or user.user_type != 'admin':
                return jsonify({'error': 'Acesso negado - apenas administradores'}), 403
            
            return f(*args, **kwargs)
        decorated_function.__name__ = f.__name__  # Preservar o nome da função
        return decorated_function
    return decorator

def log_audit(user_id, action, table_name, record_id=None, old_values=None, new_values=None):
    """Registra log de auditoria"""
    log = AuditLog(
        user_id=user_id,
        action=action,
        table_name=table_name,
        record_id=record_id,
        old_values=old_values,
        new_values=new_values,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent')
    )
    db.session.add(log)
    db.session.commit()

@admin_bp.route('/dashboard', methods=['GET'])
@jwt_required()
@require_admin()
def get_dashboard():
    """Obter dados do dashboard administrativo"""
    try:
        user_id = get_jwt_identity()
        
        # Estatísticas gerais
        total_patients = Patient.query.count()
        total_professionals = Professional.query.filter_by(is_active=True).count()
        total_appointments = Appointment.query.count()
        total_telemedicine = Appointment.query.filter_by(appointment_type='telemedicine').count()
        
        # Consultas do mês atual
        now = datetime.utcnow()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        monthly_appointments = Appointment.query.filter(
            Appointment.appointment_date >= month_start
        ).count()
        
        monthly_completed = Appointment.query.filter(
            and_(
                Appointment.appointment_date >= month_start,
                Appointment.status == 'completed'
            )
        ).count()
        
        # Consultas por tipo
        appointments_by_type = db.session.query(
            Appointment.appointment_type,
            func.count(Appointment.id)
        ).filter(
            Appointment.appointment_date >= month_start
        ).group_by(Appointment.appointment_type).all()
        
        # Consultas por status
        appointments_by_status = db.session.query(
            Appointment.status,
            func.count(Appointment.id)
        ).filter(
            Appointment.appointment_date >= month_start
        ).group_by(Appointment.status).all()
        
        # Profissionais mais ativos
        active_professionals = db.session.query(
            Professional.name,
            func.count(Appointment.id).label('appointment_count')
        ).join(Appointment).filter(
            Appointment.appointment_date >= month_start
        ).group_by(Professional.id, Professional.name).order_by(
            func.count(Appointment.id).desc()
        ).limit(5).all()
        
        dashboard_data = {
            'summary': {
                'total_patients': total_patients,
                'total_professionals': total_professionals,
                'total_appointments': total_appointments,
                'total_telemedicine': total_telemedicine,
                'monthly_appointments': monthly_appointments,
                'monthly_completed': monthly_completed,
                'completion_rate': (monthly_completed / monthly_appointments * 100) if monthly_appointments > 0 else 0
            },
            'appointments_by_type': dict(appointments_by_type),
            'appointments_by_status': dict(appointments_by_status),
            'active_professionals': [
                {'name': prof[0], 'appointments': prof[1]} 
                for prof in active_professionals
            ],
            'month': month_start.strftime('%Y-%m')
        }
        
        return jsonify(dashboard_data), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@admin_bp.route('/reports/appointments', methods=['GET'])
@jwt_required()
@require_admin()
def get_appointments_report():
    """Relatório de consultas"""
    try:
        user_id = get_jwt_identity()
        
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        professional_id = request.args.get('professional_id', type=int)
        appointment_type = request.args.get('type')
        
        query = Appointment.query
        
        if date_from:
            query = query.filter(Appointment.appointment_date >= datetime.fromisoformat(date_from))
        
        if date_to:
            query = query.filter(Appointment.appointment_date <= datetime.fromisoformat(date_to))
        
        if professional_id:
            query = query.filter_by(professional_id=professional_id)
        
        if appointment_type:
            query = query.filter_by(appointment_type=appointment_type)
        
        appointments = query.order_by(Appointment.appointment_date.desc()).all()
        
        # Estatísticas do relatório
        total_appointments = len(appointments)
        completed_appointments = len([a for a in appointments if a.status == 'completed'])
        cancelled_appointments = len([a for a in appointments if a.status == 'cancelled'])
        no_show_appointments = len([a for a in appointments if a.status == 'no_show'])
        
        report_data = {
            'appointments': [appointment.to_dict() for appointment in appointments],
            'statistics': {
                'total': total_appointments,
                'completed': completed_appointments,
                'cancelled': cancelled_appointments,
                'no_show': no_show_appointments,
                'completion_rate': (completed_appointments / total_appointments * 100) if total_appointments > 0 else 0
            },
            'filters': {
                'date_from': date_from,
                'date_to': date_to,
                'professional_id': professional_id,
                'type': appointment_type
            }
        }
        
        return jsonify(report_data), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@admin_bp.route('/reports/financial', methods=['GET'])
@jwt_required()
@require_admin()
def get_financial_report():
    """Relatório financeiro"""
    try:
        user_id = get_jwt_identity()
        
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        query = Appointment.query.filter_by(status='completed')
        
        if date_from:
            query = query.filter(Appointment.appointment_date >= datetime.fromisoformat(date_from))
        
        if date_to:
            query = query.filter(Appointment.appointment_date <= datetime.fromisoformat(date_to))
        
        appointments = query.all()
        
        # Valores simulados (em um sistema real, estes valores viriam de uma tabela de preços)
        consultation_values = {
            'presential': 150.00,
            'telemedicine': 120.00
        }
        
        total_revenue = 0
        revenue_by_type = {}
        
        for appointment in appointments:
            value = consultation_values.get(appointment.appointment_type, 100.00)
            total_revenue += value
            
            if appointment.appointment_type not in revenue_by_type:
                revenue_by_type[appointment.appointment_type] = 0
            revenue_by_type[appointment.appointment_type] += value
        
        # Receita por profissional
        revenue_by_professional = {}
        for appointment in appointments:
            professional = Professional.query.get(appointment.professional_id)
            if professional:
                value = consultation_values.get(appointment.appointment_type, 100.00)
                if professional.name not in revenue_by_professional:
                    revenue_by_professional[professional.name] = 0
                revenue_by_professional[professional.name] += value
        
        financial_data = {
            'total_revenue': total_revenue,
            'total_consultations': len(appointments),
            'average_ticket': total_revenue / len(appointments) if appointments else 0,
            'revenue_by_type': revenue_by_type,
            'revenue_by_professional': revenue_by_professional,
            'filters': {
                'date_from': date_from,
                'date_to': date_to
            }
        }
        
        return jsonify(financial_data), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@admin_bp.route('/reports/patients', methods=['GET'])
@jwt_required()
@require_admin()
def get_patients_report():
    """Relatório de pacientes"""
    try:
        user_id = get_jwt_identity()
        
        # Estatísticas de pacientes
        total_patients = Patient.query.count()
        
        # Pacientes por faixa etária
        from datetime import date
        today = date.today()
        
        age_groups = {
            '0-18': 0,
            '19-30': 0,
            '31-50': 0,
            '51-70': 0,
            '70+': 0
        }
        
        patients = Patient.query.all()
        for patient in patients:
            age = today.year - patient.birth_date.year
            if age <= 18:
                age_groups['0-18'] += 1
            elif age <= 30:
                age_groups['19-30'] += 1
            elif age <= 50:
                age_groups['31-50'] += 1
            elif age <= 70:
                age_groups['51-70'] += 1
            else:
                age_groups['70+'] += 1
        
        # Pacientes por gênero
        patients_by_gender = db.session.query(
            Patient.gender,
            func.count(Patient.id)
        ).group_by(Patient.gender).all()
        
        # Pacientes mais ativos (mais consultas)
        active_patients = db.session.query(
            Patient.name,
            func.count(Appointment.id).label('appointment_count')
        ).join(Appointment).group_by(Patient.id, Patient.name).order_by(
            func.count(Appointment.id).desc()
        ).limit(10).all()
        
        patients_data = {
            'total_patients': total_patients,
            'age_groups': age_groups,
            'patients_by_gender': dict(patients_by_gender),
            'active_patients': [
                {'name': patient[0], 'appointments': patient[1]} 
                for patient in active_patients
            ]
        }
        
        return jsonify(patients_data), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@admin_bp.route('/audit-logs', methods=['GET'])
@jwt_required()
@require_admin()
def get_audit_logs():
    """Obter logs de auditoria"""
    try:
        user_id = get_jwt_identity()
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        action = request.args.get('action')
        table_name = request.args.get('table')
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        query = AuditLog.query
        
        if action:
            query = query.filter(AuditLog.action.ilike(f'%{action}%'))
        
        if table_name:
            query = query.filter_by(table_name=table_name)
        
        if date_from:
            query = query.filter(AuditLog.created_at >= datetime.fromisoformat(date_from))
        
        if date_to:
            query = query.filter(AuditLog.created_at <= datetime.fromisoformat(date_to))
        
        logs = query.order_by(AuditLog.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'logs': [log.to_dict() for log in logs.items],
            'total': logs.total,
            'pages': logs.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500


@admin_bp.route('/users/<int:user_id>/toggle-status', methods=['PUT', 'DELETE'])
@jwt_required()
@require_admin()
def toggle_user_status(user_id):
    """Ativar/desativar usuário"""
    try:
        admin_user_id = get_jwt_identity()
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        old_values = user.to_dict()
        user.is_active = not user.is_active
        db.session.commit()
        
        # Log de auditoria
        log_audit(admin_user_id, 'TOGGLE_USER_STATUS', 'users', 
                 user_id, str(old_values), str(user.to_dict()))
        
        status = 'ativado' if user.is_active else 'desativado'
        
        return jsonify({
            'message': f'Usuário {status} com sucesso',
            'user': user.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@admin_bp.route('/professionals/<int:professional_id>/toggle-status', methods=['PUT', 'DELETE'])
@jwt_required()
@require_admin()
def toggle_professional_status(professional_id):
    """Ativar/desativar profissional"""
    try:
        admin_user_id = get_jwt_identity()
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        old_values = professional.to_dict()
        professional.is_active = not professional.is_active
        db.session.commit()
        
        # Log de auditoria
        log_audit(admin_user_id, 'TOGGLE_PROFESSIONAL_STATUS', 'professionals', 
                 professional_id, str(old_values), str(professional.to_dict()))
        
        status = 'ativado' if professional.is_active else 'desativado'
        
        return jsonify({
            'message': f'Profissional {status} com sucesso',
            'professional': professional.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@admin_bp.route('/system-stats', methods=['GET'])
@jwt_required()
@require_admin()
def get_system_stats():
    """Obter estatísticas do sistema"""
    try:
        user_id = get_jwt_identity()
        
        # Estatísticas gerais do sistema
        stats = {
            'users': {
                'total': User.query.count(),
                'active': User.query.filter_by(is_active=True).count(),
                'inactive': User.query.filter_by(is_active=False).count(),
                'by_type': dict(db.session.query(User.user_type, func.count(User.id)).group_by(User.user_type).all())
            },
            'patients': {
                'total': Patient.query.count(),
                'with_appointments': db.session.query(Patient.id).join(Appointment).distinct().count()
            },
            'professionals': {
                'total': Professional.query.count(),
                'active': Professional.query.filter_by(is_active=True).count(),
                'by_type': dict(db.session.query(Professional.professional_type, func.count(Professional.id)).group_by(Professional.professional_type).all())
            },
            'appointments': {
                'total': Appointment.query.count(),
                'this_month': Appointment.query.filter(
                    Appointment.appointment_date >= datetime.utcnow().replace(day=1)
                ).count(),
                'by_status': dict(db.session.query(Appointment.status, func.count(Appointment.id)).group_by(Appointment.status).all()),
                'by_type': dict(db.session.query(Appointment.appointment_type, func.count(Appointment.id)).group_by(Appointment.appointment_type).all())
            },
            'medical_records': {
                'total': MedicalRecord.query.count(),
                'this_month': MedicalRecord.query.filter(
                    MedicalRecord.created_at >= datetime.utcnow().replace(day=1)
                ).count()
            },
            'prescriptions': {
                'total': Prescription.query.count(),
                'digital': Prescription.query.filter_by(is_digital=True).count()
            }
        }
        
        return jsonify(stats), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
