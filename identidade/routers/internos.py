import os
import re
from datetime import datetime
from http import HTTPStatus
from typing import Annotated, Literal
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from identidade.database import get_session
from identidade.models import Usuario
from identidade.schemas import (
    MatriculaInterna,
    UsuarioInterno,
    UsuarioInternoProvisionar,
)
from identidade.security import exigir_servico, get_password_hash

router = APIRouter(prefix='/internos', tags=['internos'])


def gerar_proxima_matricula(
    session: Session, perfil: Literal['aluno', 'professor']
) -> str:
    existentes = [
        m
        for m in session.scalars(
            select(Usuario.matricula).where(Usuario.matricula.is_not(None))
        ).all()
        if m
    ]
    existentes_set = set(existentes)

    if perfil == 'professor':
        padrao = re.compile(r'^P(\d+)$')
        numeros = [
            int(match.group(1))
            for m in existentes
            if (match := padrao.match(m)) is not None
        ]
        proximo = max(numeros, default=1000) + 1
        while f'P{proximo}' in existentes_set:
            proximo += 1
        return f'P{proximo}'

    ano = datetime.now().year
    padrao = re.compile(rf'^{ano}(\d{{6}})$')
    numeros = [
        int(match.group(1))
        for m in existentes
        if (match := padrao.match(m)) is not None
    ]
    proximo = max(numeros, default=0) + 1
    while f'{ano}{proximo:06d}' in existentes_set:
        proximo += 1
    return f'{ano}{proximo:06d}'


def _gerar_cpf_placeholder(session: Session) -> str:
    while True:
        cpf = f'{uuid4().int % 10**11:011d}'
        if session.scalar(select(Usuario.id).where(Usuario.cpf == cpf)) is None:
            return cpf


@router.get('/usuarios/{usuario_id}', response_model=UsuarioInterno)
def read_usuario_interno(
    usuario_id: UUID,
    session: Annotated[Session, Depends(get_session)],
    servico: Annotated[str, Depends(exigir_servico)],
):
    usuario = session.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(
            status_code=HTTPStatus.NOT_FOUND, detail='Usuário não encontrado'
        )
    return usuario


@router.get(
    '/usuarios/por-matricula/{matricula}',
    response_model=UsuarioInterno,
)
def read_usuario_por_matricula(
    matricula: str,
    session: Annotated[Session, Depends(get_session)],
    servico: Annotated[str, Depends(exigir_servico)],
):
    usuario = session.scalar(
        select(Usuario).where(Usuario.matricula == matricula)
    )
    if usuario is None:
        raise HTTPException(
            status_code=HTTPStatus.NOT_FOUND, detail='Usuário não encontrado'
        )
    return usuario


@router.put(
    '/usuarios/{usuario_id}/matricula',
    response_model=UsuarioInterno,
)
def definir_matricula_usuario(
    usuario_id: UUID,
    dados: MatriculaInterna,
    session: Annotated[Session, Depends(get_session)],
    servico: Annotated[str, Depends(exigir_servico)],
):
    if servico != 'turma':
        raise HTTPException(
            status_code=HTTPStatus.FORBIDDEN, detail='Permissão negada'
        )

    usuario = session.get(Usuario, usuario_id)
    if usuario is None:
        raise HTTPException(
            status_code=HTTPStatus.NOT_FOUND, detail='Usuário não encontrado'
        )

    usuario.matricula = dados.matricula
    session.commit()
    session.refresh(usuario)
    return usuario


@router.post(
    '/usuarios/provisionar',
    status_code=HTTPStatus.CREATED,
    response_model=UsuarioInterno,
)
def provisionar_usuario_interno(
    dados: UsuarioInternoProvisionar,
    session: Annotated[Session, Depends(get_session)],
    servico: Annotated[str, Depends(exigir_servico)],
):
    if servico != 'turma':
        raise HTTPException(
            status_code=HTTPStatus.FORBIDDEN, detail='Permissão negada'
        )

    if dados.usuario_id is not None:
        usuario = session.get(Usuario, dados.usuario_id)
        if usuario is None:
            raise HTTPException(
                status_code=HTTPStatus.NOT_FOUND,
                detail='Usuário não encontrado',
            )
        if not usuario.matricula:
            usuario.matricula = dados.matricula or gerar_proxima_matricula(
                session, dados.perfil
            )
            try:
                session.commit()
            except IntegrityError:
                session.rollback()
                raise HTTPException(
                    status_code=HTTPStatus.CONFLICT,
                    detail='Matrícula já cadastrada',
                )
            session.refresh(usuario)
        return usuario

    matricula = dados.matricula or gerar_proxima_matricula(
        session, dados.perfil
    )
    if (
        session.scalar(
            select(Usuario.id).where(Usuario.matricula == matricula)
        )
        is not None
    ):
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT, detail='Matrícula já cadastrada'
        )

    prefixo_nome = 'Professor' if dados.perfil == 'professor' else 'Aluno'
    nome = dados.nome or f'{prefixo_nome} {matricula}'
    email = dados.email or f'{matricula.lower()}@episteme.dev'
    if (
        session.scalar(select(Usuario.id).where(Usuario.email == email))
        is not None
    ):
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT, detail='Email já cadastrado'
        )

    senha = get_password_hash(os.environ.get('SEED_SENHA', 'senha123456'))
    usuario = Usuario(
        nome=nome,
        senha=senha,
        email=email,
        cpf=_gerar_cpf_placeholder(session),
        telefone='+5511999990000',
        e_admin=False,
        matricula=matricula,
    )
    session.add(usuario)
    try:
        session.commit()
    except IntegrityError:
        session.rollback()
        raise HTTPException(
            status_code=HTTPStatus.CONFLICT,
            detail='Usuário ou matrícula já cadastrado',
        )
    session.refresh(usuario)
    return usuario
