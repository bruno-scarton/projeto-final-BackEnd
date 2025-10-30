#!/usr/bin/env python3
"""
Script de inicialização do banco de dados
SGHSS - Sistema de Gestão Hospitalar e de Serviços de Saúde
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

# Importar do arquivo app.py na raiz
import importlib.util
spec = importlib.util.spec_from_file_location("app", "app.py")
app_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(app_module)
from app.models.database import db
from app.models.database import User, Patient, Professional, Schedule, Appointment, MedicalRecord, Prescription
from datetime import datetime, date, time, timedelta
import os

def create_tables():
    """Criar todas as tabelas do banco de dados"""
    app = app_module.create_app()
    with app.app_context():
        db.create_all()
        print("✅ Tabelas criadas com sucesso!")

def create_sample_data():
    """Criar dados de exemplo para teste"""
    app = app_module.create_app()
    with app.app_context():
        # Limpar dados existentes
        db.drop_all()
        db.create_all()
        
        print("📊 Criando dados de exemplo...")
        
        # Criar usuário admin
        admin_user = User(
            email='admin@vidaplus.com',
            user_type='admin'
        )
        admin_user.set_password('admin123')
        db.session.add(admin_user)
        
        # Criar usuário paciente
        patient_user = User(
            email='paciente@teste.com',
            user_type='patient'
        )
        patient_user.set_password('paciente123')
        db.session.add(patient_user)
        db.session.flush()
        
        # Criar perfil do paciente
        patient = Patient(
            user_id=patient_user.id,
            cpf='12345678901',
            name='João Silva',
            birth_date=date(1985, 5, 15),
            gender='M',
            phone='(11) 99999-9999',
            address='Rua das Flores, 123 - São Paulo/SP',
            emergency_contact='Maria Silva',
            emergency_phone='(11) 88888-8888',
            allergies='Penicilina',
            chronic_diseases='Hipertensão'
        )
        db.session.add(patient)
        
        # Criar usuário profissional
        professional_user = User(
            email='medico@teste.com',
            user_type='professional'
        )
        professional_user.set_password('medico123')
        db.session.add(professional_user)
        db.session.flush()
        
        # Criar perfil do profissional
        professional = Professional(
            user_id=professional_user.id,
            cpf='98765432100',
            name='Dr. Carlos Santos',
            birth_date=date(1980, 3, 20),
            gender='M',
            phone='(11) 77777-7777',
            address='Av. Paulista, 1000 - São Paulo/SP',
            professional_type='doctor',
            specialty='Cardiologia',
            crm='123456',
            license_number='CRM-SP 123456'
        )
        db.session.add(professional)
        db.session.flush()
        
        # Criar agenda do profissional
        schedule_monday = Schedule(
            professional_id=professional.id,
            day_of_week=0,  # Segunda-feira
            start_time=time(8, 0),
            end_time=time(17, 0)
        )
        db.session.add(schedule_monday)
        
        schedule_tuesday = Schedule(
            professional_id=professional.id,
            day_of_week=1,  # Terça-feira
            start_time=time(8, 0),
            end_time=time(17, 0)
        )
        db.session.add(schedule_tuesday)
        
        schedule_wednesday = Schedule(
            professional_id=professional.id,
            day_of_week=2,  # Quarta-feira
            start_time=time(8, 0),
            end_time=time(17, 0)
        )
        db.session.add(schedule_wednesday)
        
        # Criar consultas de exemplo
        appointment1 = Appointment(
            patient_id=patient.id,
            professional_id=professional.id,
            appointment_type='presential',
            appointment_date=datetime.now() + timedelta(days=1),
            duration_minutes=30,
            status='scheduled',
            notes='Consulta de rotina'
        )
        db.session.add(appointment1)
        
        appointment2 = Appointment(
            patient_id=patient.id,
            professional_id=professional.id,
            appointment_type='telemedicine',
            appointment_date=datetime.now() + timedelta(days=3),
            duration_minutes=30,
            status='scheduled',
            notes='Teleconsulta para acompanhamento'
        )
        db.session.add(appointment2)
        
        # Criar prontuário médico
        medical_record = MedicalRecord(
            patient_id=patient.id,
            professional_id=professional.id,
            appointment_id=appointment1.id,
            record_type='consultation',
            diagnosis='Hipertensão arterial controlada',
            symptoms='Dor de cabeça ocasional',
            treatment='Manter medicação atual',
            observations='Paciente em bom estado geral'
        )
        db.session.add(medical_record)
        
        # Criar prescrição
        prescription = Prescription(
            patient_id=patient.id,
            professional_id=professional.id,
            prescription_type='medication',
            medication_name='Losartana 50mg',
            dosage='1 comprimido',
            frequency='1x ao dia',
            duration='30 dias',
            instructions='Tomar pela manhã',
            is_digital=True
        )
        db.session.add(prescription)
        
        # Commit das alterações
        db.session.commit()
        
        print("✅ Dados de exemplo criados com sucesso!")
        print("\n📋 Credenciais de acesso:")
        print("👨‍💼 Admin: admin@vidaplus.com / admin123")
        print("👤 Paciente: paciente@teste.com / paciente123")
        print("👨‍⚕️ Médico: medico@teste.com / medico123")

def main():
    """Função principal"""
    print("🏥 SGHSS - Sistema de Gestão Hospitalar e de Serviços de Saúde")
    print("=" * 60)
    
    choice = input("Escolha uma opção:\n1. Criar apenas tabelas\n2. Criar tabelas + dados de exemplo\nOpção: ")
    
    if choice == '1':
        create_tables()
    elif choice == '2':
        create_sample_data()
    else:
        print("❌ Opção inválida!")
        return
    
    print("\n🚀 Sistema inicializado com sucesso!")
    print("Para executar o servidor: python app.py")

if __name__ == '__main__':
    main()
