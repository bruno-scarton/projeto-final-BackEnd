from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.database import db, User, Patient, MedicalRecord, Prescription, Appointment, AuditLog
from datetime import datetime, date
from sqlalchemy import and_, or_

patients_bp = Blueprint('patients', __name__)

def require_role(allowed_roles):
    """Decorator para verificar permissões de usuário"""
    def decorator(f):
        def decorated_function(*args, **kwargs):
            user_id = get_jwt_identity()
            user = User.query.get(user_id)
            
            if not user or user.user_type not in allowed_roles:
                return jsonify({'error': 'Acesso negado'}), 403
            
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

@patients_bp.route('/', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_patients():
    """Listar todos os pacientes (apenas admin e profissionais)"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        search = request.args.get('search', '')
        
        query = Patient.query
        
        if search:
            query = query.filter(
                or_(
                    Patient.name.ilike(f'%{search}%'),
                    Patient.cpf.ilike(f'%{search}%')
                )
            )
        
        patients = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'patients': [patient.to_dict() for patient in patients.items],
            'total': patients.total,
            'pages': patients.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@patients_bp.route('/<int:patient_id>', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_patient(patient_id):
    """Obter dados de um paciente específico"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        patient = Patient.query.get(patient_id)
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Pacientes só podem ver seus próprios dados
        if user.user_type == 'patient' and patient.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        return jsonify({'patient': patient.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@patients_bp.route('/<int:patient_id>', methods=['PUT'])
@jwt_required()
@require_role(['admin', 'patient'])
def update_patient(patient_id):
    """Atualizar dados do paciente"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        patient = Patient.query.get(patient_id)
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Pacientes só podem atualizar seus próprios dados
        if user.user_type == 'patient' and patient.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        old_values = patient.to_dict()
        
        # Campos que podem ser atualizados
        updatable_fields = ['name', 'phone', 'address', 'emergency_contact', 'emergency_phone', 'allergies', 'chronic_diseases']
        
        for field in updatable_fields:
            if field in data:
                setattr(patient, field, data[field])
        
        patient.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'UPDATE', 'patients', patient_id, str(old_values), str(patient.to_dict()))
        
        return jsonify({
            'message': 'Paciente atualizado com sucesso',
            'patient': patient.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@patients_bp.route('/<int:patient_id>/medical-history', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_medical_history(patient_id):
    """Obter histórico médico do paciente"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        patient = Patient.query.get(patient_id)
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Pacientes só podem ver seu próprio histórico
        if user.user_type == 'patient' and patient.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        # Buscar prontuários médicos
        medical_records = MedicalRecord.query.filter_by(patient_id=patient_id).order_by(MedicalRecord.created_at.desc()).all()
        
        # Buscar prescrições
        prescriptions = Prescription.query.filter_by(patient_id=patient_id).order_by(Prescription.created_at.desc()).all()
        
        # Buscar consultas
        appointments = Appointment.query.filter_by(patient_id=patient_id).order_by(Appointment.appointment_date.desc()).all()
        
        return jsonify({
            'patient': patient.to_dict(),
            'medical_records': [record.to_dict() for record in medical_records],
            'prescriptions': [prescription.to_dict() for prescription in prescriptions],
            'appointments': [appointment.to_dict() for appointment in appointments]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@patients_bp.route('/<int:patient_id>/appointments', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_patient_appointments(patient_id):
    """Obter consultas do paciente"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        patient = Patient.query.get(patient_id)
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Pacientes só podem ver suas próprias consultas
        if user.user_type == 'patient' and patient.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        status = request.args.get('status')
        appointment_type = request.args.get('type')
        
        query = Appointment.query.filter_by(patient_id=patient_id)
        
        if status:
            query = query.filter_by(status=status)
        
        if appointment_type:
            query = query.filter_by(appointment_type=appointment_type)
        
        appointments = query.order_by(Appointment.appointment_date.desc()).all()
        
        return jsonify({
            'appointments': [appointment.to_dict() for appointment in appointments]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@patients_bp.route('/<int:patient_id>/notifications', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_patient_notifications(patient_id):
    """Obter notificações do paciente"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        patient = Patient.query.get(patient_id)
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Pacientes só podem ver suas próprias notificações
        if user.user_type == 'patient' and patient.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        # Buscar consultas próximas (próximos 7 dias)
        from datetime import timedelta
        next_week = datetime.utcnow() + timedelta(days=7)
        
        upcoming_appointments = Appointment.query.filter(
            and_(
                Appointment.patient_id == patient_id,
                Appointment.appointment_date >= datetime.utcnow(),
                Appointment.appointment_date <= next_week,
                Appointment.status == 'scheduled'
            )
        ).order_by(Appointment.appointment_date.asc()).all()
        
        # Buscar prescrições recentes
        recent_prescriptions = Prescription.query.filter_by(patient_id=patient_id).order_by(Prescription.created_at.desc()).limit(5).all()
        
        notifications = []
        
        # Notificações de consultas próximas
        for appointment in upcoming_appointments:
            notifications.append({
                'type': 'appointment_reminder',
                'message': f'Você tem uma consulta agendada para {appointment.appointment_date.strftime("%d/%m/%Y às %H:%M")}',
                'appointment_id': appointment.id,
                'date': appointment.appointment_date.isoformat()
            })
        
        # Notificações de prescrições
        for prescription in recent_prescriptions:
            notifications.append({
                'type': 'prescription',
                'message': f'Nova prescrição: {prescription.medication_name or prescription.prescription_type}',
                'prescription_id': prescription.id,
                'date': prescription.created_at.isoformat()
            })
        
        return jsonify({
            'notifications': notifications,
            'count': len(notifications)
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@patients_bp.route('/search', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def search_patients():
    """Buscar pacientes por critérios"""
    try:
        search_term = request.args.get('q', '')
        if not search_term:
            return jsonify({'error': 'Termo de busca é obrigatório'}), 400
        
        patients = Patient.query.filter(
            or_(
                Patient.name.ilike(f'%{search_term}%'),
                Patient.cpf.ilike(f'%{search_term}%'),
                Patient.phone.ilike(f'%{search_term}%')
            )
        ).limit(20).all()
        
        return jsonify({
            'patients': [patient.to_dict() for patient in patients]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
