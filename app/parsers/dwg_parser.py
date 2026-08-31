import ezdxf
from typing import Dict, Any, List

def parse_dwg_dxf_file(file_path: str) -> Dict[str, Any]:
    # Handles DXF directly or DWG if converted/accessible via ezdxf
    layers = []
    entities_count = {}
    texts = []

    try:
        doc = ezdxf.readfile(file_path)
        msp = doc.modelspace()

        for layer in doc.layers:
            layers.append(layer.dxf.name)

        for entity in msp:
            e_type = entity.dxftype()
            entities_count[e_type] = entities_count.get(e_type, 0) + 1

            if e_type in ['TEXT', 'MTEXT']:
                txt = getattr(entity.dxf, 'text', '') or getattr(entity, 'text', '')
                if txt.strip():
                    texts.append(txt.strip())

    except Exception as e:
        # Fallback or error recording
        return {
            "error": f"Ошибка чтения файла схемы DWG/DXF: {str(e)}",
            "layers": [],
            "texts": [],
            "entities_count": {}
        }

    return {
        "layers": layers,
        "entities_count": entities_count,
        "texts": texts
    }
