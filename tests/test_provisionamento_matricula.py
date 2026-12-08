from datetime import datetime, timedelta, timezone
from http import HTTPStatus

from jwt import encode

from identidade.models import Usuario
from identidade.security import get_password_hash
from identidade.settings import Settings


def _headers_servico(nome_servico: str = 'turma') -> dict[str, str]:
    settings = Settings()
    token = encode(
        {
            'sub': f'servico:{nome_servico}',
            'servico': nome_servico,
            'exp': datetime.now(tz=timezone.utc) + timedelta(minutes=5),
        },
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM,
    )
    return {'Authorization': f'Bearer {token}'}


def test_provisionar_professor_gera_matricula_sequencial(client, session):
    existente = Usuario(
        nome='Prof Existente',
        senha=get_password_hash('senha123456'),
        email='p1003@episteme.dev',
        cpf='00000000001',
        telefone='+5511999990001',
        e_admin=False,
        matricula='P1003',
    )
    session.add(existente)
    session.commit()

    r1 = client.post(
        '/internos/usuarios/provisionar',
        headers=_headers_servico('turma'),
        json={'perfil': 'professor', 'nome': 'Dra. Fernanda Lima'},
    )
    assert r1.status_code == HTTPStatus.CREATED
    assert r1.json()['matricula'] == 'P1004'
    assert r1.json()['nome'] == 'Dra. Fernanda Lima'

    r2 = client.post(
        '/internos/usuarios/provisionar',
        headers=_headers_servico('turma'),
        json={'perfil': 'professor', 'nome': 'Prof. Marcos'},
    )
    assert r2.status_code == HTTPStatus.CREATED
    assert r2.json()['matricula'] == 'P1005'


def test_provisionar_aluno_gera_matricula_ano_sequencial(client):
    ano = datetime.now().year
    r1 = client.post(
        '/internos/usuarios/provisionar',
        headers=_headers_servico('turma'),
        json={'perfil': 'aluno', 'nome': 'João Pedro'},
    )
    assert r1.status_code == HTTPStatus.CREATED
    assert r1.json()['matricula'] == f'{ano}000001'
    assert r1.json()['nome'] == 'João Pedro'

    r2 = client.post(
        '/internos/usuarios/provisionar',
        headers=_headers_servico('turma'),
        json={'perfil': 'aluno', 'nome': 'Maria Clara'},
    )
    assert r2.status_code == HTTPStatus.CREATED
    assert r2.json()['matricula'] == f'{ano}000002'


def test_provisionar_atribui_matricula_a_usuario_existente_sem_matricula(
    client, session
):
    usuario = Usuario(
        nome='Sem Matricula',
        senha=get_password_hash('senha123456'),
        email='sem.matricula@episteme.dev',
        cpf='00000000002',
        telefone='+5511999990002',
        e_admin=False,
        matricula=None,
    )
    session.add(usuario)
    session.commit()

    resp = client.post(
        '/internos/usuarios/provisionar',
        headers=_headers_servico('turma'),
        json={'perfil': 'professor', 'usuario_id': str(usuario.id)},
    )
    assert resp.status_code == HTTPStatus.CREATED
    assert resp.json()['id'] == str(usuario.id)
    assert resp.json()['matricula'] == 'P1001'


def test_provisionar_negado_para_outro_servico(client):
    resp = client.post(
        '/internos/usuarios/provisionar',
        headers=_headers_servico('academico'),
        json={'perfil': 'aluno', 'nome': 'Bloqueado'},
    )
    assert resp.status_code == HTTPStatus.FORBIDDEN
