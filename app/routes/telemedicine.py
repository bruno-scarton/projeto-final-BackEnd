from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.database import db, User, Patient, Professional, Appointment, MedicalRecord, Prescription, AuditLog
from datetime import datetime
import uuid
import json

telemedicine_bp = Blueprint('telemedicine', __name__)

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

@telemedicine_bp.route('/consultations', methods=['POST'])
@jwt_required()
@require_role(['admin', 'professional'])
def start_teleconsultation():
    """Iniciar consulta de telemedicina"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        required_fields = ['patient_id', 'appointment_id']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Verificar se o paciente existe
        patient = Patient.query.get(data['patient_id'])
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Verificar se a consulta existe
        appointment = Appointment.query.get(data['appointment_id'])
        if not appointment:
            return jsonify({'error': 'Consulta não encontrada'}), 404
        
        # Verificar se é uma consulta de telemedicina
        if appointment.appointment_type != 'telemedicine':
            return jsonify({'error': 'Esta não é uma consulta de telemedicina'}), 400
        
        # Verificar se o profissional tem permissão
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional or appointment.professional_id != professional.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        # Verificar se a consulta está agendada
        if appointment.status != 'scheduled':
            return jsonify({'error': 'Consulta não está agendada'}), 400
        
        # Verificar se é o horário da consulta (permitir 15 minutos antes)
        from datetime import timedelta
        now = datetime.utcnow()
        appointment_start = appointment.appointment_date
        appointment_end = appointment_start + timedelta(minutes=appointment.duration_minutes)
        
        if now < appointment_start - timedelta(minutes=15):
            return jsonify({'error': 'Ainda não é o horário da consulta'}), 400
        
        if now > appointment_end:
            return jsonify({'error': 'Horário da consulta já passou'}), 400
        
        # Gerar link da videochamada (simulado)
        consultation_id = str(uuid.uuid4())
        video_link = f"https://telemedicine.vidaplus.com/consultation/{consultation_id}"
        
        # Atualizar status da consulta
        appointment.status = 'in_progress'
        appointment.notes = f"Consulta iniciada em {now.isoformat()}. Link: {video_link}"
        appointment.updated_at = now
        
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'START_TELECONSULTATION', 'appointments', appointment.id, 
                 None, f"Consulta iniciada - Link: {video_link}")
        
        return jsonify({
            'message': 'Consulta de telemedicina iniciada',
            'consultation_id': consultation_id,
            'video_link': video_link,
            'appointment': appointment.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/consultations/<int:appointment_id>/end', methods=['POST'])
@jwt_required()
@require_role(['admin', 'professional'])
def end_teleconsultation(appointment_id):
    """Finalizar consulta de telemedicina"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Consulta não encontrada'}), 404
        
        # Verificar se é uma consulta de telemedicina
        if appointment.appointment_type != 'telemedicine':
            return jsonify({'error': 'Esta não é uma consulta de telemedicina'}), 400
        
        # Verificar permissões
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional or appointment.professional_id != professional.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        if appointment.status != 'in_progress':
            return jsonify({'error': 'Consulta não está em andamento'}), 400
        
        data = request.get_json()
        
        # Atualizar status da consulta
        appointment.status = 'completed'
        appointment.updated_at = datetime.utcnow()
        
        if data and 'notes' in data:
            appointment.notes = data['notes']
        
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'END_TELECONSULTATION', 'appointments', appointment_id)
        
        return jsonify({
            'message': 'Consulta de telemedicina finalizada',
            'appointment': appointment.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/consultations/<int:appointment_id>/record', methods=['POST'])
@jwt_required()
@require_role(['admin', 'professional'])
def create_teleconsultation_record(appointment_id):
    """Criar prontuário da consulta de telemedicina"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        appointment = Appointment.query.get(appointment_id)
        if not appointment:
            return jsonify({'error': 'Consulta não encontrada'}), 404
        
        # Verificar se é uma consulta de telemedicina
        if appointment.appointment_type != 'telemedicine':
            return jsonify({'error': 'Esta não é uma consulta de telemedicina'}), 400
        
        # Verificar permissões
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional or appointment.professional_id != professional.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        required_fields = ['diagnosis', 'symptoms', 'treatment']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Criar prontuário médico
        medical_record = MedicalRecord(
            patient_id=appointment.patient_id,
            professional_id=appointment.professional_id,
            appointment_id=appointment_id,
            record_type='teleconsultation',
            diagnosis=data['diagnosis'],
            symptoms=data['symptoms'],
            treatment=data['treatment'],
            observations=data.get('observations', '')
        )
        
        db.session.add(medical_record)
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'CREATE', 'medical_records', medical_record.id, 
                 None, str(medical_record.to_dict()))
        
        return jsonify({
            'message': 'Prontuário criado com sucesso',
            'medical_record': medical_record.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/prescriptions', methods=['POST'])
@jwt_required()
@require_role(['admin', 'professional'])
def create_digital_prescription():
    """Criar prescrição digital"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        required_fields = ['patient_id']
        for field in required_fields:
            if field not in data:
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Verificar se o paciente existe
        patient = Patient.query.get(data['patient_id'])
        if not patient:
            return jsonify({'error': 'Paciente não encontrado'}), 404
        
        # Verificar permissões
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional:
                return jsonify({'error': 'Profissional não encontrado'}), 404
        else:
            # Admin pode prescrever em nome de qualquer profissional
            # Se não especificado, usar o primeiro profissional disponível
            if 'professional_id' not in data:
                professional = Professional.query.filter_by(is_active=True).first()
                if not professional:
                    return jsonify({'error': 'Nenhum profissional ativo encontrado'}), 404
            else:
                professional = Professional.query.get(data['professional_id'])
                if not professional:
                    return jsonify({'error': 'Profissional não encontrado'}), 404
        
        # Criar prescrição digital
        prescription = Prescription(
            patient_id=data['patient_id'],
            professional_id=professional.id,
            prescription_type=data.get('prescription_type', 'medication'),
            medication_name=data.get('medication_name', ''),
            dosage=data.get('dosage', ''),
            frequency=data.get('frequency', ''),
            duration=data.get('duration', ''),
            instructions=data.get('instructions', ''),
            is_digital=True
        )
        
        db.session.add(prescription)
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'CREATE', 'prescriptions', prescription.id, 
                 None, str(prescription.to_dict()))
        
        return jsonify({
            'message': 'Prescrição digital criada com sucesso',
            'prescription': prescription.to_dict()
        }), 201
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/prescriptions/<int:prescription_id>', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional', 'patient'])
def get_digital_prescription(prescription_id):
    """Obter prescrição digital"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        prescription = Prescription.query.get(prescription_id)
        if not prescription:
            return jsonify({'error': 'Prescrição não encontrada'}), 404
        
        # Verificar permissões
        if user.user_type == 'patient':
            patient = Patient.query.filter_by(user_id=user_id).first()
            if not patient or prescription.patient_id != patient.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        elif user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if not professional or prescription.professional_id != professional.id:
                return jsonify({'error': 'Acesso negado'}), 403
        
        return jsonify({
            'prescription': prescription.to_dict()
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/consultations/active', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_active_consultations():
    """Obter consultas de telemedicina ativas"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        query = Appointment.query.filter(
            Appointment.appointment_type == 'telemedicine',
            Appointment.status == 'in_progress'
        )
        
        # Profissionais só veem suas próprias consultas
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if professional:
                query = query.filter_by(professional_id=professional.id)
            else:
                return jsonify({'consultations': []}), 200
        
        consultations = query.order_by(Appointment.appointment_date.desc()).all()
        
        return jsonify({
            'consultations': [consultation.to_dict() for consultation in consultations]
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/statistics', methods=['GET'])
@jwt_required()
@require_role(['admin', 'professional'])
def get_telemedicine_statistics():
    """Obter estatísticas de telemedicina"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        # Consultas de telemedicina do mês atual
        from datetime import datetime, timedelta
        now = datetime.utcnow()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        
        query = Appointment.query.filter(
            Appointment.appointment_type == 'telemedicine',
            Appointment.appointment_date >= month_start
        )
        
        # Profissionais só veem suas próprias estatísticas
        if user.user_type == 'professional':
            professional = Professional.query.filter_by(user_id=user_id).first()
            if professional:
                query = query.filter_by(professional_id=professional.id)
            else:
                return jsonify({'statistics': {}}), 200
        
        total_consultations = query.count()
        completed_consultations = query.filter_by(status='completed').count()
        cancelled_consultations = query.filter_by(status='cancelled').count()
        
        # Consultas por dia da semana
        consultations_by_day = {}
        for i in range(7):
            day_consultations = query.filter(
                Appointment.appointment_date >= month_start + timedelta(days=i),
                Appointment.appointment_date < month_start + timedelta(days=i+1)
            ).count()
            consultations_by_day[i] = day_consultations
        
        statistics = {
            'total_consultations': total_consultations,
            'completed_consultations': completed_consultations,
            'cancelled_consultations': cancelled_consultations,
            'completion_rate': (completed_consultations / total_consultations * 100) if total_consultations > 0 else 0,
            'consultations_by_day': consultations_by_day,
            'month': month_start.strftime('%Y-%m')
        }
        
        return jsonify({'statistics': statistics}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/prescriptions/<int:prescription_id>', methods=['PUT'])
@jwt_required()
@require_role(['admin', 'professional'])
def update_prescription(prescription_id):
    """Atualizar prescrição"""
    try:
        user_id = get_jwt_identity()
        
        prescription = Prescription.query.get(prescription_id)
        if not prescription:
            return jsonify({'error': 'Prescrição não encontrada'}), 404
        
        # Verificar permissões
        user = User.query.get(user_id)
        if user.user_type == 'professional':
            if prescription.professional.user_id != user_id:
                return jsonify({'error': 'Acesso negado'}), 403
        # Admin pode editar qualquer prescrição
        
        data = request.get_json()
        if not data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        old_values = prescription.to_dict()
        
        # Atualizar campos permitidos
        if 'medication_name' in data:
            prescription.medication_name = data['medication_name']
        if 'dosage' in data:
            prescription.dosage = data['dosage']
        if 'frequency' in data:
            prescription.frequency = data['frequency']
        if 'duration' in data:
            prescription.duration = data['duration']
        if 'instructions' in data:
            prescription.instructions = data['instructions']
        
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'UPDATE_PRESCRIPTION', 'prescriptions', 
                 prescription_id, str(old_values), str(prescription.to_dict()))
        
        return jsonify({
            'message': 'Prescrição atualizada com sucesso',
            'prescription': prescription.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@telemedicine_bp.route('/prescriptions/<int:prescription_id>/cancel', methods=['PUT', 'DELETE'])
@jwt_required()
@require_role(['admin', 'professional'])
def cancel_prescription(prescription_id):
    """Cancelar prescrição"""
    try:
        user_id = get_jwt_identity()
        
        prescription = Prescription.query.get(prescription_id)
        if not prescription:
            return jsonify({'error': 'Prescrição não encontrada'}), 404
        
        # Verificar permissões
        user = User.query.get(user_id)
        if user.user_type == 'professional':
            if prescription.professional.user_id != user_id:
                return jsonify({'error': 'Acesso negado'}), 403
        # Admin pode cancelar qualquer prescrição
        
        old_values = prescription.to_dict()
        
        # Marcar como cancelada (adicionar campo status se necessário)
        prescription.instructions = f"[CANCELADA] {prescription.instructions}"
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'CANCEL_PRESCRIPTION', 'prescriptions', 
                 prescription_id, str(old_values), str(prescription.to_dict()))
        
        return jsonify({
            'message': 'Prescrição cancelada com sucesso',
            'prescription': prescription.to_dict()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
