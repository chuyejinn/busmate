import { useEffect, useRef, useState } from "react";
import { VOICE_COPY } from "../constants";
import { getJson } from "../api";
import { effect } from "../media";
import { missionLine } from "../trip";
import Icon from "../components/Icon";
import TabBar from "../components/TabBar";

const C = VOICE_COPY.missions;
const POLL_MS = 15000; // 이동 중에 열어 두면 체크가 저절로 바뀐다

// 노선 미션(7): 실제 노선도처럼 세로 노선 + 구간마다 미션. 미션은 해내면 서버 기록으로 자동 체크된다(손으로 체크할 수 없다)
export default function Missions({ go }) {
  const [data, setData] = useState(undefined); // {missions, pos} | null(오늘 이동 없음)
  const [failed, setFailed] = useState(false);
  const doneBefore = useRef(null);

  useEffect(() => {
    let stopped = false;
    const load = async () => {
      try {
        const { missions } = await getJson("/stats");
        const pos = missions
          ? await getJson(`/plans/${missions.plan_id}/position`)
          : null;
        if (stopped) return;
        // 새로 해낸 미션이 있으면 "띵"(SPEC 8.1)
        if (
          missions &&
          doneBefore.current !== null &&
          missions.done > doneBefore.current
        )
          effect("ding");
        doneBefore.current = missions ? missions.done : null;
        setData(missions ? { missions, pos } : null);
      } catch {
        if (!stopped) setFailed(true);
      }
    };
    load();
    const timer = setInterval(
      () => document.visibilityState === "visible" && load(),
      POLL_MS,
    );
    return () => {
      stopped = true;
      clearInterval(timer);
    };
  }, []);

  const rows = data ? missionLine(data.pos, data.missions) : [];
  const pos = data?.pos;
  // 남은 미션을 누르면 하던 곳(듣기 화면)으로 간다. 퀴즈 차례면 거기서 퀴즈로 이어진다. 체크는 여전히 자동이다(DEC-100)
  const open =
    pos && pos.phase !== "done"
      ? () => go(`/trip/${data.missions.plan_id}`)
      : null;
  const missionList = (list) =>
    list?.length > 0 && (
      <ul className="m-ms">
        {list.map((m) => (
          <li
            key={m.text}
            className={m.done ? "ms done" : "ms"}
            onClick={m.done || !open ? undefined : open}
            role={m.done || !open ? undefined : "button"}
          >
            <span className="cb" aria-hidden="true">
              {m.done && <Icon name="check" size={14} strokeWidth={2.4} />}
            </span>
            <span className="ms-t">{m.text}</span>
          </li>
        ))}
      </ul>
    );
  return (
    <section className="screen charcoal">
      <div className="scroll">
        <div className="pad">
          <header className="app-head">
            <h1 className="h-28">{C.title}</h1>
            {data && (
              <span className="coral b">
                {C.done(data.missions.done)}
                <span className="t2">{C.total(data.missions.total)}</span>
              </span>
            )}
          </header>
          {data === undefined && (
            <p className="desc-14 mt-4">{failed ? C.loadError : C.loading}</p>
          )}
          {data === null && <p className="desc-14 mt-4">{C.empty}</p>}
          {data && (
            <>
              <p className="desc-14 mt-4">
                {pos.route_name
                  ? C.subRoute(
                      pos.route_name,
                      pos.boarded_at ?? VOICE_COPY.home.now,
                      pos.arrive_time,
                    )
                  : C.sub}
              </p>
              <div className="mline">
                {rows.map((r, i) =>
                  r.type === "stop" ? (
                    <div key={i}>
                      <div className="m-stop">
                        <span
                          className={
                            r.coral
                              ? "st-c coral"
                              : r.on
                                ? "st-c white"
                                : "st-c"
                          }
                        />
                        <b>{r.name}</b>
                        <span className="desc-12 r">{r.note}</span>
                      </div>
                      {r.missions?.length > 0 && (
                        <div className="m-leg end">
                          {missionList(r.missions)}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div
                      key={i}
                      className={`m-leg ${r.kind === "wait" ? "wait" : ""} ${r.state}`}
                    >
                      {r.here && (
                        <span className="m-bus">
                          <Icon name="bus" size={16} />
                        </span>
                      )}
                      <div className="m-seg">
                        {r.kind === "wait" ? (
                          <span className="chip-s gray">{r.chip}</span>
                        ) : (
                          r.bus && <span className="chip-bus">{r.bus}</span>
                        )}
                        <span className="desc-14">{r.text}</span>
                        {r.here && <span className="here">{C.here}</span>}
                      </div>
                      {missionList(r.missions)}
                    </div>
                  ),
                )}
              </div>
              {pos.phase !== "done" && (
                <button className="btn-primary line wide mt-16" onClick={open}>
                  {C.toListen}
                </button>
              )}
            </>
          )}
        </div>
      </div>
      <TabBar current="missions" go={go} />
    </section>
  );
}
