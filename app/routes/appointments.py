from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.database import db, User, Patient, Professional, Appointment, Schedule, AuditLog
from datetime import datetime, timedelta, time
from sqlalchemy import and_, or_

appointments_bp = Blueprint('appointments', __name__)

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

def is_time_available(professional_id, appointment_date, duration_minutes=30):
    """Verifica se o horário está disponível para o profissional"""
    # Verificar se o profissional tem horário cadastrado para o dia da semana
    day_of_week = appointment_date.weekday()
    schedule = Schedule.query.filter_by(
        professional_id=professional_id,
        day_of_week=day_of_week,
        is_active=True
    ).first()
    
    if not schedule:
        return False, "Profissional não tem horário cadastrado para este dia"
    
    # Verificar se o horário está dentro do horário de trabalho
    appointment_time = appointment_date.time()
    if appointment_time < schedule.start_time or appointment_time >= schedule.end_time:
        return False, "Horário fora do expediente do profissional"
    
    # Verificar conflitos com outras consultas
    end_time = appointment_date + timedelta(minutes=duration_minutes)
    
    conflicting_appointments = Appointment.query.filter(
        and_(
            Appointment.professional_id == professional_id,
            Appointment.status.in_(['scheduled', 'completed']),
            or_(
                and_(
                    Appointment.appointment_date <= appointment_date,
                    Appointment.appointment_date + timedelta(minutes=Appointment.duration_minutes) > appointment_date
                ),
                and_(
                    Appointment.appointment_date < end_time,
                    Appointment.appointment_date >= appointment_date
                )
            )
        )
    ).first()
    
    if conflicting_appointments:
        return False, "Horário já ocupado por outra consulta"
    
    return True, "Horário disponível"

@appointments_bp.route('/', methods=['POST'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def create_appointment():
    """Criar nova consulta"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        required_fields = ['patient_id', 'professional_id', 'appointment_type', 'appointment_date']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Verificar se paciente existe
        patient = Patient.query.get(data['patient_id'])
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Verificar se profissional existe
        professional = Professional.query.get(data['professional_id'])
        if not professional:
            return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Pacientes só podem agendar para si mesmos
        if user.user_type == 'patient' and patient.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        # Profissionais só podem agendar para seus pacientes
        if user.user_type == 'professional' and professional.user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        # Converter data
        try:
            if 'T' in data['appointment_date']:
                appointment_date = datetime.fromisoformat(data['appointment_date'].replace('Z', '+00:00'))
            else:
                appointment_date = datetime.fromisoformat(data['appointment_date'])
        except ValueError:
            return jsonify({'error': 'Formato de data inválido'}), 400
        
        duration_minutes = data.get('duration_minutes', 30)
        
        # Verificar se a data não é no passado (com margem de 1 hora)
        if appointment_date < datetime.utcnow() - timedelta(hours=1):
            return jsonify({'error': 'Não é possível agendar consultas no passado'}), 400
        
        # Verificar disponibilidade básica (simplificada)
        try:
            # Verificar se profissional existe e está ativo
            professional = Professional.query.get(data['professional_id'])
            if not professional or not professional.is_active:
                return jsonify({'error': 'Profissional não encontrado ou inativo'}), 400
        except Exception as e:
            return jsonify({'error': f'Erro na verificação: {str(e)}'}), 400
        
        # Criar consulta
        appointment = Appointment(
            patient_id=data['patient_id'],
            professional_id=data['professional_id'],
            appointment_type=data['appointment_type'],
            appointment_date=appointment_date,
            duration_minutes=duration_minutes,
            notes=data.get('notes', '')
        )
        
        db.session.add(appointment)
        db.session.commit()
        
        # Log de auditoria (simplificado)
        try:
            log_audit(user_id, 'CREATE', 'appointments', appointment.id, None, str(appointment.to_dict()))
        except:
            pass  # Log não é crítico
        
        return jsonify({
            'message': 'Consulta agendada com sucesso',
            'appointment': appointment.to_dict()
        }), 201
        
    except ValueError as e:
        return jsonify({'error': f'Erro de formato de data: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@appointments_bp.route('/', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_appointments():
    """Listar consultas"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 10, type=int)
        status = request.args.get('status')
        appointment_type = request.args.get('type')
        professional_id = request.args.get('professional_id', type=int)
        patient_id = request.args.get('patient_id', type=int)
        date_from = request.args.get('date_from')
        date_to = request.args.get('date_to')
        
        query = Appointment.query
        
        # Filtros baseados no tipo de usuário
        if user.user_type == 'patient':
            patient = Patient.query.filter_by(user_id=user_id).first()
            if patient:
                query = query.filter_by(patient_id=patient.id)
            else:
                return jsonify({'appointments': [], 'total': 0}), 200
        
        elif user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if professional:
                query = query.filter_by(professional_id=professional.id)
            else:
                return jsonify({'appointments': [], 'total': 0}), 200
        
        # Filtros adicionais
        if status:
            query = query.filter_by(status=status)
        
        if appointment_type:
            query = query.filter_by(appointment_type=appointment_type)
        
        if professional_id:
            query = query.filter_by(professional_id=professional_id)
        
        if patient_id:
            query = query.filter_by(patient_id=patient_id)
        
        if date_from:
            query = query.filter(Appointment.appointment_date >= datetime.fromisoformat(date_from))
        
        if date_to:
            query = query.filter(Appointment.appointment_date <= datetime.fromisoformat(date_to))
        
        appointments = query.order_by(Appointment.appointment_date.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'appointments': [appointment.to_dict() for appointment in appointments.items],
            'total': appointments.total,
            'pages': appointments.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@appointments_bp.route('/<int:appointment_id>', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_appointment(appointment_id):
    """Obter consulta específica"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Consulta não encontrada'}), 404
        
        # Verificar permissões
        if user.user_type == 'patient':
            patient = Patient.query.filter_by(user_id=user_id).first()
            if not patient or appointment.patient_id != patient.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        elif user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional or appointment.professional_id != professional.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        return jsonify({'appointment': appointment.to_dict()}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@appointments_bp.route('/<int:appointment_id>', methods=['PUT'])
@jwt_required()
@require_role(['admin', 'professional'])
def update_appointment(appointment_id):
    """Atualizar consulta"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Consulta não encontrada'}), 404
        
        # Profissionais só podem atualizar suas próprias consultas (exceto admin)
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional or appointment.professional_id != professional.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        old_values = appointment.to_dict()
        
        # Campos que podem ser atualizados
        if 'status' in data:
            appointment.status = data['status']
        
        if 'notes' in data:
            appointment.notes = data['notes']
        
        if 'appointment_date' in data:
            new_date = datetime.fromisoformat(data['appointment_date'].replace('Z', '+00:00'))
            
            # Verificar disponibilidade se mudando a data
            if new_date != appointment.appointment_date:
                is_available, message = is_time_available(
                    appointment.professional_id, 
                    new_date, 
                    appointment.duration_minutes
                )
                
                if not is_available:
                    return jsonify({'error': message}), 400
                
                appointment.appointment_date = new_date
        
        appointment.updated_at = datetime.utcnow()
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'UPDATE', 'appointments', appointment_id, str(old_values), str(appointment.to_dict()))
        
        return jsonify({
            'message': 'Consulta atualizada com sucesso',
            'appointment': appointment.to_dict()
        }), 200
        
    except ValueError as e:
        return jsonify({'error': f'Erro de formato de data: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500


@appointments_bp.route('/availability/<int:professional_id>', methods=['GET'])
@jwt_required()
def get_availability(professional_id):
    """Obter horários disponíveis do profissional"""
    try:
        date_str = request.args.get('date')
        if not date_str:
            return jsonify({'error': 'Data é obrigatória'}), 400
        
        target_date = datetime.fromisoformat(date_str).date()
        
        # Verificar se o profissional tem horário para este dia
        day_of_week = target_date.weekday()
        schedule = Schedule.query.filter_by(
            professional_id=professional_id,
            day_of_week=day_of_week,
            is_active=True
        ).first()
        
        if not schedule:
            return jsonify({'available_times': []}), 200
        
        # Buscar consultas já agendadas para este dia
        start_datetime = datetime.combine(target_date, schedule.start_time)
        end_datetime = datetime.combine(target_date, schedule.end_time)
        
        booked_appointments = Appointment.query.filter(
            and_(
                Appointment.professional_id == professional_id,
                Appointment.appointment_date >= start_datetime,
                Appointment.appointment_date < end_datetime,
                Appointment.status.in_(['scheduled', 'completed'])
            )
        ).order_by(Appointment.appointment_date).all()
        
        # Gerar horários disponíveis
        available_times = []
        current_time = start_datetime
        
        for appointment in booked_appointments:
            # Adicionar horários disponíveis antes desta consulta
            while current_time + timedelta(minutes=30) <= appointment.appointment_date:
                available_times.append(current_time.strftime('%H:%M'))
                current_time += timedelta(minutes=30)
            
            # Pular para depois desta consulta
            current_time = appointment.appointment_date + timedelta(minutes=appointment.duration_minutes)
        
        # Adicionar horários restantes até o fim do expediente
        while current_time + timedelta(minutes=30) <= end_datetime:
            available_times.append(current_time.strftime('%H:%M'))
            current_time += timedelta(minutes=30)
        
        return jsonify({
            'date': target_date.isoformat(),
            'professional_id': professional_id,
            'available_times': available_times
        }), 200
        
    except ValueError as e:
        return jsonify({'error': f'Erro de formato de data: {str(e)}'}), 400
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@appointments_bp.route('/<int:appointment_id>/cancel', methods=['PUT', 'DELETE'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def cancel_appointment(appointment_id):
    """Cancelar consulta"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Consulta não encontrada'}), 404
        
        # Verificar permissões
        if user.user_type == 'patient':
            if appointment.patient.user_id != user_id:
                return jsonify({'error': 'Acesso negado'}), 403
        elif user.user_type == 'professional':
            if appointment.professional.user_id != user_id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        # Verificar se pode cancelar
        if appointment.status == 'cancelled':
            return jsonify({'error': 'Consulta já foi cancelada'}), 400
        elif appointment.status == 'completed':
            return jsonify({'error': 'Não é possível cancelar consulta já realizada'}), 400
        
        old_values = appointment.to_dict()
        appointment.status = 'cancelled'
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'CANCEL_APPOINTMENT', 'appointments', 
                 appointment_id, str(old_values), str(appointment.to_dict()))
        
        return jsonify({
            'message': 'Consulta cancelada com sucesso',
            'appointment': appointment.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
