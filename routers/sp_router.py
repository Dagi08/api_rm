from fastapi import APIRouter, HTTPException
from services.sp_service import ejecutar_sp_net
from services.sp_netAll_service import sp_netAll

router = APIRouter(
    prefix="/sp",
    tags=["Store Procedures"]
)

@router.get("/prueba")
def ejecutar_sp(num_doc: str, tipo_doc: str):
    try:
        if not num_doc.isdigit():
            raise HTTPException(
                status_code=400,
                detail="num_doc debe contener solo números"
            )

        if len(num_doc) > 12:
            raise HTTPException(
                status_code=400,
                detail="num_doc no puede tener más de 12 caracteres"
            )

        num_doc = num_doc.zfill(12)
        #print(num_doc)
        result = ejecutar_sp_net(num_doc, tipo_doc)

        return {
            "success": True,
            "rows": len(result),
            "data": result
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/netall")
def ejecutar_sp_netAll(num_ruc: str, tipo_doc: str):
    try:
        if not num_ruc.isdigit():
            raise HTTPException(
                status_code=400,
                detail="num_ruc debe contener solo números"
            )

        if len(num_ruc) > 12:
            raise HTTPException(
                status_code=400,
                detail="num_ruc no puede tener más de 12 caracteres"
            )

        # -------- NORMALIZACIÓN --------
        if num_ruc.startswith("10"):  
            # Persona Natural con negocio
            num_ruc = num_ruc[2:-1]

        elif num_ruc.startswith("20"):
            # Persona Jurídica
            num_ruc = num_ruc

        #print("en el router",num_ruc)
        num_ruc = num_ruc.zfill(12)
        #print(num_doc)
        result = sp_netAll(num_ruc, tipo_doc)

        return {
            "success": True,
            "rows": len(result),
            "data": result
        }

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
