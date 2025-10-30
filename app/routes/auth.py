from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from app.models.database import db, User, Patient, Professional, AuditLog
from datetime import datetime
import re

auth_bp = Blueprint('auth', __name__)

def validate_email(email):
    """Valida formato do email"""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def validate_cpf(cpf):
    """Valida CPF brasileiro"""
    if not cpf:
        return False
        
    cpf = re.sub(r'[^0-9]', '', cpf)
    if len(cpf) != 11:
        return False
    
    # Verifica se todos os dígitos são iguais
    if cpf == cpf[0] * 11:
        return False
    
    try:
        # Validação do primeiro dígito verificador
        sum1 = sum(int(cpf[i]) * (10 - i) for i in range(9))
        digit1 = 11 - (sum1 % 11)
        if digit1 >= 10:
            digit1 = 0
        
        # Validação do segundo dígito verificador
        sum2 = sum(int(cpf[i]) * (11 - i) for i in range(10))
        digit2 = 11 - (sum2 % 11)
        if digit2 >= 10:
            digit2 = 0
        
        return int(cpf[9]) == digit1 and int(cpf[10]) == digit2
    except (ValueError, IndexError):
        return False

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

@auth_bp.route('/register', methods=['POST'])
def register():
    """Registro de novos usuários"""
    try:
        data = request.get_json()
        
        # Validações obrigatórias
        required_fields = ['email', 'password', 'user_type']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({'error': f'Campo {field} é obrigatório'}), 400
        
        # Validação do email
        if not validate_email(data['email']):
            return jsonify({'error': 'Email inválido'}), 400
        
        # Verificar se email já existe
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'error': 'Email já cadastrado'}), 400
        
        # Validação do tipo de usuário
        if data['user_type'] not in ['patient', 'professional', 'admin']:
            return jsonify({'error': 'Tipo de usuário inválido'}), 400
        
        # Criar usuário
        user = User(
            email=data['email'],
            user_type=data['user_type']
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.flush()  # Para obter o ID
        
        # Criar perfil específico baseado no tipo
        if data['user_type'] == 'patient':
            if not all(field in data for field in ['cpf', 'name', 'birth_date', 'gender', 'phone', 'address', 'emergency_contact', 'emergency_phone']):
                return jsonify({'error': 'Dados do paciente incompletos'}), 400
            
            if not validate_cpf(data['cpf']):
                return jsonify({'error': 'CPF inválido'}), 400
            
            if Patient.query.filter_by(cpf=data['cpf']).first():
                return jsonify({'error': 'CPF já cadastrado'}), 400
            
            patient = Patient(
                user_id=user.id,
                cpf=data['cpf'],
                name=data['name'],
                birth_date=datetime.strptime(data['birth_date'], '%Y-%m-%d').date(),
                gender=data['gender'],
                phone=data['phone'],
                address=data['address'],
                emergency_contact=data['emergency_contact'],
                emergency_phone=data['emergency_phone'],
                allergies=data.get('allergies'),
                chronic_diseases=data.get('chronic_diseases')
            )
            db.session.add(patient)
            
        elif data['user_type'] == 'professional':
            if not all(field in data for field in ['cpf', 'name', 'birth_date', 'gender', 'phone', 'address', 'professional_type']):
                return jsonify({'error': 'Dados do profissional incompletos'}), 400
            
            if not validate_cpf(data['cpf']):
                return jsonify({'error': 'CPF inválido'}), 400
            
            if Professional.query.filter_by(cpf=data['cpf']).first():
                return jsonify({'error': 'CPF já cadastrado'}), 400
            
            professional = Professional(
                user_id=user.id,
                cpf=data['cpf'],
                name=data['name'],
                birth_date=datetime.strptime(data['birth_date'], '%Y-%m-%d').date(),
                gender=data['gender'],
                phone=data['phone'],
                address=data['address'],
                professional_type=data['professional_type'],
                specialty=data.get('specialty'),
                crm=data.get('crm'),
                license_number=data.get('license_number')
            )
            db.session.add(professional)
        
        db.session.commit()
        
        # Log de auditoria
        log_audit(user.id, 'CREATE', 'users', user.id, None, str(user.to_dict()))
        
        return jsonify({
            'message': 'Usuário registrado com sucesso',
            'user_id': user.id,
            'user_type': user.user_type
        }), 201
        
    except ValueError as e:
        return jsonify({'error': f'Erro de formato de data: {str(e)}'}), 400
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@auth_bp.route('/login', methods=['POST'])
def login():
    """Login de usuários"""
    try:
        data = request.get_json()
        
        if not data or not data.get('email') or not data.get('password'):
            return jsonify({'error': 'Email e senha são obrigatórios'}), 400
        
        user = User.query.filter_by(email=data['email']).first()
        
        if not user or not user.check_password(data['password']):
            return jsonify({'error': 'Credenciais inválidas'}), 401
        
        if not user.is_active:
            return jsonify({'error': 'Usuário inativo'}), 401
        
        # Criar token JWT
        access_token = create_access_token(identity=user.id)
        
        # Log de auditoria
        log_audit(user.id, 'LOGIN', 'users', user.id)
        
        return jsonify({
            'access_token': access_token,
            'user': user.to_dict(),
            'profile': get_user_profile(user)
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@auth_bp.route('/profile', methods=['GET'])
@jwt_required()
def get_profile():
    """Obter perfil do usuário logado"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        return jsonify({
            'user': user.to_dict(),
            'profile': get_user_profile(user)
        }), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

@auth_bp.route('/change-password', methods=['PUT'])
@jwt_required()
def change_password():
    """Alterar senha do usuário"""
    try:
        user_id = get_jwt_identity()
        user = User.query.get(user_id)
        
        if not user:
            return jsonify({'error': 'Usuário não encontrado'}), 404
        
        data = request.get_json()
        
        if not data or not data.get('current_password') or not data.get('new_password'):
            return jsonify({'error': 'Senha atual e nova senha são obrigatórias'}), 400
        
        if not user.check_password(data['current_password']):
            return jsonify({'error': 'Senha atual incorreta'}), 401
        
        old_values = {'password_hash': user.password_hash}
        user.set_password(data['new_password'])
        new_values = {'password_hash': user.password_hash}
        
        db.session.commit()
        
        # Log de auditoria
        log_audit(user_id, 'UPDATE', 'users', user_id, str(old_values), str(new_values))
        
        return jsonify({'message': 'Senha alterada com sucesso'}), 200
        
    except Exception as e:
        db.session.rollback()
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500

def get_user_profile(user):
    """Obtém o perfil específico do usuário"""
    if user.user_type == 'patient' and user.patient:
        return user.patient.to_dict()
    elif user.user_type == 'professional' and user.professional:
        return user.professional.to_dict()
    return None

@auth_bp.route('/logout', methods=['POST'])
@jwt_required()
def logout():
    """Logout do usuário"""
    try:
        user_id = get_jwt_identity()
        
        # Log de auditoria
        log_audit(user_id, 'LOGOUT', 'users', user_id)
        
        return jsonify({'message': 'Logout realizado com sucesso'}), 200
        
    except Exception as e:
        return jsonify({'error': f'Erro interno: {str(e)}'}), 500
