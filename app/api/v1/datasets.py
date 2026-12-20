from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, File, Request, Response, UploadFile, status

from app.schemas.dataset import DatasetRead
from app.services.datasets import DatasetService

router = APIRouter(prefix="/datasets", tags=["datasets"])


def get_dataset_service(request: Request) -> DatasetService:
    return request.app.state.dataset_service


Service = Annotated[DatasetService, Depends(get_dataset_service)]


@router.post("", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
def upload_dataset(
    response: Response,
    service: Service,
    file: Annotated[UploadFile, File(description="UTF-8 CSV or JSON sales dataset")],
) -> DatasetRead:
    dataset = service.create(file.filename, file.content_type, file.file)
    response.headers["Location"] = f"/api/v1/datasets/{dataset.id}"
    return dataset


@router.get("", response_model=list[DatasetRead])
def list_datasets(service: Service) -> list[DatasetRead]:
    return service.list()


@router.get("/{dataset_id}", response_model=DatasetRead)
def get_dataset(dataset_id: UUID, service: Service) -> DatasetRead:
    return service.get(dataset_id)


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_dataset(dataset_id: UUID, service: Service) -> Response:
    service.delete(dataset_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
