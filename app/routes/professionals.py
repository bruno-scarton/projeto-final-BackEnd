from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.database import db, User, Professional, Schedule, Appointment, MedicalRecord, Prescription, AuditLog
from datetime import datetime, time
from sqlalchemy import and_, or_

professionals_bp = Blueprint('professionals', __name__)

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

@professionals_bp.route('/', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_professionals():
    """Listar todos os profissionais"""
    try:
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        search = request.args.get('search', '')
        professional_type = request.args.get('type', '')
        specialty = request.args.get('specialty', '')
        
        query = Professional.query.filter_by(is_active=True)
        
        if search:
            query = query.filter(
                or_(
                    Professional.name.ilike(f'%{search}%'),
                    Professional.cpf.ilike(f'%{search}%'),
                    Professional.crm.ilike(f'%{search}%')
                )
            )
        
        if professional_type:
            query = query.filter_by(professional_type=professional_type)
        
        if specialty:
            query = query.filter(Professional.specialty.ilike(f'%{specialty}%'))
        
        professionals = query.paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'professionals': [professional.to_dict() for professional in professionals.items],
            'total': professionals.total,
            'pages': professionals.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_professional(professional_id):
    """Obter dados de um profissional específico"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem ver seus próprios dados (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        return jsonify({'professional': professional.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>', methods=['PUT'])
@jwt_required()
@require_role(['admin', 'professional'])
def update_professional(professional_id):
    """Atualizar dados do profissional"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem atualizar seus próprios dados (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        old_values = professional.to_dict()
        
        # Campos que podem ser atualizados
        updatable_fields = ['name', 'phone', 'address', 'specialty', 'license_number']
        
        for field in updatable_fields:
            if field in data:
                setattr(professional, field, data[field])
        
        professional.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'UPDATE', 'professionals', professional_id, str(old_values), str(professional.to_dict()))
        
        return jsonify({
            'message': 'Profissional atualizado com sucesso',
            'professional': professional.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>/schedule', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_professional_schedule(professional_id):
    """Obter agenda do profissional"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem ver sua própria agenda (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        schedules = Schedule.query.filter_by(professional_id=professional_id, is_active=True).all()
        
        return jsonify({
            'professional': professional.to_dict(),
            'schedules': [schedule.to_dict() for schedule in schedules]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>/schedule', methods=['POST'])
@jwt_required()
@require_role(['admin', 'professional'])
def create_schedule(professional_id):
    """Criar horário na agenda do profissional"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem gerenciar sua própria agenda (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        required_fields = ['day_of_week', 'start_time', 'end_time']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Verificar se já existe horário para o mesmo dia
        existing_schedule = Schedule.query.filter_by(
            professional_id=professional_id,
            day_of_week=data['day_of_week'],
            is_active=True
        ).first()
        
        if existing_schedule:
            return jsonify({'error': 'Já existe horário cadastrado para este dia'}), 400
        
        schedule = Schedule(
            professional_id=professional_id,
            day_of_week=data['day_of_week'],
            start_time=datetime.strptime(data['start_time'], '%H:%M').time(),
            end_time=datetime.strptime(data['end_time'], '%H:%M').time()
        )
        
        db.session.add(schedule)
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'CREATE', 'schedules', schedule.id, None, str(schedule.to_dict()))
        
        return jsonify({
            'message': 'Horário criado com sucesso',
            'schedule': schedule.to_dict()
        }), 201
        
    except ValueError as e:
        return jsonify({'error': f'Erro de formato de horário: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>/schedule/<int:schedule_id>', methods=['PUT'])
@jwt_required()
@require_role(['admin', 'professional'])
def update_schedule(professional_id, schedule_id):
    """Atualizar horário na agenda do profissional"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem gerenciar sua própria agenda (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        schedule = Schedule.query.filter_by(id=schedule_id, professional_id=professional_id).first()
        if not schedule:
            return jsonify({'error': 'Horário não encontrado'}), 404
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        old_values = schedule.to_dict()
        
        if 'start_time' in data:
            schedule.start_time = datetime.strptime(data['start_time'], '%H:%M').time()
        
        if 'end_time' in data:
            schedule.end_time = datetime.strptime(data['end_time'], '%H:%M').time()
        
        if 'is_active' in data:
            schedule.is_active = data['is_active']
        
        schedule.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'UPDATE', 'schedules', schedule_id, str(old_values), str(schedule.to_dict()))
        
        return jsonify({
            'message': 'Horário atualizado com sucesso',
            'schedule': schedule.to_dict()
        }), 200
        
    except ValueError as e:
        return jsonify({'error': f'Erro de formato de horário: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>/appointments', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_professional_appointments(professional_id):
    """Obter consultas do profissional"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem ver suas próprias consultas (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        status = request.args.get('status')
        appointment_type = request.args.get('type')
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        query = Appointment.query.filter_by(professional_id=professional_id)
        
        if status:
            query = query.filter_by(status=status)
        
        if appointment_type:
            query = query.filter_by(appointment_type=appointment_type)
        
        if date_from:
            query = query.filter(Appointment.appointment_date >= datetime.fromisoformat(date_from))
        
        if date_to:
            query = query.filter(Appointment.appointment_date <= datetime.fromisoformat(date_to))
        
        appointments = query.order_by(Appointment.appointment_date.desc()).all()
        
        return jsonify({
            'appointments': [appointment.to_dict() for appointment in appointments]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/<int:professional_id>/patients', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_professional_patients(professional_id):
    """Obter pacientes atendidos pelo profissional"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        professional = Professional.query.get(professional_id)
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Profissionais só podem ver seus próprios pacientes (exceto admin)
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        # Buscar pacientes únicos que já foram atendidos pelo profissional
        appointments = Appointment.query.filter_by(professional_id=professional_id).all()
        patient_ids = list(set([appointment.patient_id for appointment in appointments]))
        
        patients = []
        for patient_id in patient_ids:
            patient = db.session.query(Professional).join(Appointment).filter(Appointment.patient_id == patient_id).first()
            if patient:
                patients.append(patient.to_dict())
        
        return jsonify({
            'patients': patients
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/specialties', methods=['GET'])
@jwt_required()
def get_specialties():
    """Obter lista de especialidades disponíveis"""
    try:
        specialties = db.session.query(Professional.specialty).filter(
            Professional.specialty.isnot(None),
            Professional.specialty != '',
            Professional.is_active == True
        ).distinct().all()
        
        specialty_list = [specialty[0] for specialty in specialties if specialty[0]]
        
        return jsonify({
            'specialties': sorted(specialty_list)
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@professionals_bp.route('/types', methods=['GET'])
@jwt_required()
def get_professional_types():
    """Obter tipos de profissionais disponíveis"""
    try:
        types = db.session.query(Professional.professional_type).filter(
            Professional.is_active == True
        ).distinct().all()
        
        type_list = [type[0] for type in types if type[0]]
        
        return jsonify({
            'types': sorted(type_list)
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
