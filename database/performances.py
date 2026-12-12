def save_performance(db, payload: dict) -> str:
    return db.rpc("save_performance", {"p": payload}).execute().data


def delete_performance(db, performance_id: str):
    db.table("performances").delete().eq("id", performance_id).execute()
