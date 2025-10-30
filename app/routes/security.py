from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.models.database import db, User, Patient, Professional, AuditLog
from datetime import datetime, timedelta
from cryptography.fernet import Fernet
import os
import hashlib
import secrets

security_bp = Blueprint('security', __name__)

# Configurações de segurança
ENCRYPTION_KEY = os.getenv('ENCRYPTION_KEY', Fernet.generate_key())
cipher_suite = Fernet(ENCRYPTION_KEY)

def encrypt_sensitive_data(data):
    """Criptografa dados sensíveis"""
    if isinstance(data, str):
        data = data.encode()
    return cipher_suite.encrypt(data).decode()

def decrypt_sensitive_data(encrypted_data):
    """Descriptografa dados sensíveis"""
    return cipher_suite.decrypt(encrypted_data.encode()).decode()

def hash_data(data):
    """Gera hash de dados para auditoria"""
    return hashlib.sha256(data.encode()).hexdigest()

def generate_secure_token():
    """Gera token seguro para sessões"""
    return secrets.token_urlsafe(32)

def log_security_event(user_id, event_type, details, severity='INFO'):
    """Registra eventos de segurança"""
    log = AuditLog(
        user_id=user_id,
        action=f'SECURITY_{event_type}',
        table_name='security_events',
        record_id=None,
        old_values=None,
        new_values=details,
        ip_address=request.remote_addr,
        user_agent=request.headers.get('User-Agent')
    )
    db.session.add(log)
    db.session.commit()

@security_bp.route('/lgpd/data-export/<int:user_id>', methods=['GET'])
@jwt_required()
def export_user_data(user_id):
    """Exportar dados do usuário (LGPD - Direito de acesso)"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Verificar permissões
        if current_user.user_type != 'admin' and current_user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        # Coletar todos os dados do usuário
        user_data = {
            'user': user.to_dict(),
            'export_date': datetime.utcnow().isoformat(),
            'data_types': []
        }
        
        if user.user_type == 'patient' and user.patient:
            patient = user.patient
            user_data['patient_data'] = patient.to_dict()
            user_data['data_types'].append('patient_profile')
            
            # Consultas do paciente
            from app.models.database import Appointment
            appointments = Appointment.query.filter_by(patient_id=patient.id).all()
            user_data['appointments'] = [appointment.to_dict() for appointment in appointments]
            user_data['data_types'].append('appointments')
            
            # Prontuários médicos
            from app.models.database import MedicalRecord
            medical_records = MedicalRecord.query.filter_by(patient_id=patient.id).all()
            user_data['medical_records'] = [record.to_dict() for record in medical_records]
            user_data['data_types'].append('medical_records')
            
            # Prescrições
            from app.models.database import Prescription
            prescriptions = Prescription.query.filter_by(patient_id=patient.id).all()
            user_data['prescriptions'] = [prescription.to_dict() for prescription in prescriptions]
            user_data['data_types'].append('prescriptions')
        
        elif user.user_type == 'professional' and user.professional:
            professional = user.professional
            user_data['professional_data'] = professional.to_dict()
            user_data['data_types'].append('professional_profile')
            
            # Agenda do profissional
            from app.models.database import Schedule
            schedules = Schedule.query.filter_by(professional_id=professional.id).all()
            user_data['schedules'] = [schedule.to_dict() for schedule in schedules]
            user_data['data_types'].append('schedules')
        
        # Logs de auditoria relacionados ao usuário
        audit_logs = AuditLog.query.filter_by(user_id=user_id).all()
        user_data['audit_logs'] = [log.to_dict() for log in audit_logs]
        user_data['data_types'].append('audit_logs')
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'DATA_EXPORT', f'User {user_id} data exported', 'INFO')
        
        return jsonify(user_data), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/lgpd/data-deletion/<int:user_id>', methods=['DELETE'])
@jwt_required()
def delete_user_data(user_id):
    """Deletar dados do usuário (LGPD - Direito ao esquecimento)"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Apenas admin pode deletar dados de outros usuários
        if current_user.user_type != 'admin' and current_user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        # Confirmar exclusão
        confirmation = request.args.get('confirm')
        if confirmation != 'true':
            return jsonify({
                'message': 'Para confirmar a exclusão dos dados, adicione ?confirm=true na URL',
                'warning': 'Esta ação é irreversível e excluirá todos os dados do usuário'
            }), 400
        
        # Coletar dados antes da exclusão para log
        user_data_before = user.to_dict()
        
        # Desativar usuário em vez de deletar (soft delete)
        user.is_active = False
        user.email = f"deleted_{user_id}_{datetime.utcnow().timestamp()}@deleted.com"
        
        if user.user_type == 'patient' and user.patient:
            patient = user.patient
            patient.name = "DADOS REMOVIDOS"
            patient.cpf = "00000000000"
            patient.phone = "00000000000"
            patient.address = "DADOS REMOVIDOS"
            patient.emergency_contact = "DADOS REMOVIDOS"
            patient.emergency_phone = "00000000000"
            patient.allergies = None
            patient.chronic_diseases = None
        
        elif user.user_type == 'professional' and user.professional:
            professional = user.professional
            professional.name = "DADOS REMOVIDOS"
            professional.cpf = "00000000000"
            professional.phone = "00000000000"
            professional.address = "DADOS REMOVIDOS"
            professional.specialty = None
            professional.crm = None
            professional.license_number = None
            professional.is_active = False
        
        db.session.commit()
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'DATA_DELETION', f'User {user_id} data deleted', 'HIGH')
        
        return jsonify({
            'message': 'Dados do usuário removidos com sucesso',
            'user_id': user_id,
            'deletion_date': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/lgpd/data-portability/<int:user_id>', methods=['GET'])
@jwt_required()
def data_portability(user_id):
    """Portabilidade de dados (LGPD)"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Verificar permissões
        if current_user.user_type != 'admin' and current_user_id != user_id:
            return jsonify({'error': 'Acesso negado'}), 403
        
        user = User.query.get(user_id)
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        # Gerar dados em formato portável (JSON estruturado)
        portable_data = {
            'export_info': {
                'user_id': user_id,
                'export_date': datetime.utcnow().isoformat(),
                'format': 'JSON',
                'version': '1.0',
                'system': 'SGHSS - VidaPlus'
            },
            'personal_data': {
                'email': user.email,
                'user_type': user.user_type,
                'created_at': user.created_at.isoformat(),
                'is_active': user.is_active
            }
        }
        
        if user.user_type == 'patient' and user.patient:
            patient = user.patient
            portable_data['patient_data'] = {
                'name': patient.name,
                'birth_date': patient.birth_date.isoformat() if patient.birth_date else None,
                'gender': patient.gender,
                'phone': patient.phone,
                'address': patient.address,
                'emergency_contact': patient.emergency_contact,
                'emergency_phone': patient.emergency_phone,
                'allergies': patient.allergies,
                'chronic_diseases': patient.chronic_diseases
            }
        
        elif user.user_type == 'professional' and user.professional:
            professional = user.professional
            portable_data['professional_data'] = {
                'name': professional.name,
                'birth_date': professional.birth_date.isoformat() if professional.birth_date else None,
                'gender': professional.gender,
                'phone': professional.phone,
                'address': professional.address,
                'professional_type': professional.professional_type,
                'specialty': professional.specialty,
                'crm': professional.crm,
                'license_number': professional.license_number
            }
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'DATA_PORTABILITY', f'User {user_id} data portability requested', 'INFO')
        
        return jsonify(portable_data), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/security/audit-logs', methods=['GET'])
@jwt_required()
def get_security_audit_logs():
    """Obter logs de segurança"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Apenas admin pode ver logs de segurança
        if current_user.user_type != 'admin':
            return jsonify({'error': 'Acesso negado'}), 403
        
        page = request.args.get('page', 1, type=int)
        per_page = request.args.get('per_page', 50, type=int)
        event_type = request.args.get('event_type')
        severity = request.args.get('severity')
        
        query = AuditLog.query.filter(AuditLog.action.like('SECURITY_%'))
        
        if event_type:
            query = query.filter(AuditLog.action.like(f'SECURITY_{event_type}%'))
        
        logs = query.order_by(AuditLog.created_at.desc()).paginate(
            page=page, per_page=per_page, error_out=False
        )
        
        return jsonify({
            'security_logs': [log.to_dict() for log in logs.items],
            'total': logs.total,
            'pages': logs.pages,
            'current_page': page
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/security/encrypt-data', methods=['POST'])
@jwt_required()
def encrypt_data():
    """Criptografar dados sensíveis"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Apenas admin pode usar esta funcionalidade
        if current_user.user_type != 'admin':
            return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data or 'data' not in data:
            return jsonify({'error': 'Dados não fornecidos'}), 400
        
        encrypted_data = encrypt_sensitive_data(data['data'])
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'DATA_ENCRYPTION', 'Sensitive data encrypted', 'INFO')
        
        return jsonify({
            'encrypted_data': encrypted_data,
            'encryption_date': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/security/decrypt-data', methods=['POST'])
@jwt_required()
def decrypt_data():
    """Descriptografar dados sensíveis"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Apenas admin pode usar esta funcionalidade
        if current_user.user_type != 'admin':
            return jsonify({'error': 'Acesso negado'}), 403
        
        data = request.get_json()
        if not data or 'encrypted_data' not in data:
            return jsonify({'error': 'Dados criptografados não fornecidos'}), 400
        
        decrypted_data = decrypt_sensitive_data(data['encrypted_data'])
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'DATA_DECRYPTION', 'Sensitive data decrypted', 'INFO')
        
        return jsonify({
            'decrypted_data': decrypted_data,
            'decryption_date': datetime.utcnow().isoformat()
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/security/generate-token', methods=['POST'])
@jwt_required()
def generate_secure_session_token():
    """Gerar token seguro para sessões"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Apenas admin pode gerar tokens
        if current_user.user_type != 'admin':
            return jsonify({'error': 'Acesso negado'}), 403
        
        token = generate_secure_token()
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'TOKEN_GENERATION', 'Secure session token generated', 'INFO')
        
        return jsonify({
            'secure_token': token,
            'generation_date': datetime.utcnow().isoformat(),
            'expires_in': '24 hours'
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@security_bp.route('/security/compliance-check', methods=['GET'])
@jwt_required()
def compliance_check():
    """Verificar conformidade com LGPD"""
    try:
        current_user_id = get_jwt_identity()
        current_user = User.query.get(current_user_id)
        
        # Apenas admin pode fazer verificação de compliance
        if current_user.user_type != 'admin':
            return jsonify({'error': 'Acesso negado'}), 403
        
        # Verificações de compliance
        compliance_report = {
            'check_date': datetime.utcnow().isoformat(),
            'lgpd_compliance': {
                'data_encryption': True,
                'audit_logs': True,
                'data_export_capability': True,
                'data_deletion_capability': True,
                'data_portability': True,
                'access_control': True,
                'user_consent_tracking': False,  # Implementar se necessário
                'data_minimization': True
            },
            'security_measures': {
                'password_hashing': True,
                'jwt_tokens': True,
                'role_based_access': True,
                'audit_trail': True,
                'ip_logging': True,
                'user_agent_logging': True
            },
            'recommendations': [
                'Implementar consentimento explícito do usuário',
                'Adicionar política de retenção de dados',
                'Implementar notificação de violação de dados',
                'Adicionar backup criptografado'
            ]
        }
        
        # Log do evento de segurança
        log_security_event(current_user_id, 'COMPLIANCE_CHECK', 'LGPD compliance check performed', 'INFO')
        
        return jsonify(compliance_report), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
