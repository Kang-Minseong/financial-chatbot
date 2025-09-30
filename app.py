import streamlit as st
import json
import os
import openai

# --- 1. 초기 설정 및 함수 정의 ---

# 페이지 기본 설정
st.set_page_config(
    page_title="AI 금융 교육 챗봇",
    page_icon="🤖",
    layout="centered",
)

# OpenAI API 키 설정
try:
    openai.api_key = st.secrets["OPENAI_API_KEY"]
except (FileNotFoundError, KeyError):
    st.error("'.streamlit/secrets.toml' 파일에 OpenAI API 키를 정확히 설정해주세요.")
    st.stop()

# 데이터 로딩 함수 (캐시 사용으로 성능 최적화)
@st.cache_data
def load_json_data(file_path):
    if not os.path.exists(file_path): return None
    with open(file_path, 'r', encoding='utf-8') as f:
        return json.load(f)

@st.cache_data
def load_markdown_content(file_path):
    if not os.path.exists(file_path): return "학습 콘텐츠를 준비 중입니다."
    with open(file_path, 'r', encoding='utf-8') as f:
        return f.read()

# 세션 상태 초기화
def initialize_session_state():
    # 페이지 흐름 관리
    if 'current_page' not in st.session_state: st.session_state.current_page = 'home'
    
    # 레벨 테스트 상태
    if 'level' not in st.session_state: st.session_state.level = None
    if 'lt_current_q' not in st.session_state: st.session_state.lt_current_q = 0
    if 'lt_score' not in st.session_state: st.session_state.lt_score = 0
    if 'lt_user_answers' not in st.session_state: st.session_state.lt_user_answers = []
    
    # 학습 및 퀴즈 상태
    if 'current_week' not in st.session_state: st.session_state.current_week = 1
    if 'current_day' not in st.session_state: st.session_state.current_day = 1
    if 'dq_current_q' not in st.session_state: st.session_state.dq_current_q = 0
    if 'dq_total_q' not in st.session_state: st.session_state.dq_total_q = 0
    if 'dq_score' not in st.session_state: st.session_state.dq_score = 0
    if 'all_incorrect_answers' not in st.session_state: st.session_state.all_incorrect_answers = []
    if 'chat_messages' not in st.session_state: st.session_state.chat_messages = []

# --- 2. 페이지 렌더링 함수들 ---

# 1. 홈 페이지
def render_home_page():
    st.title("AI 금융 교육 챗봇 🤖")
    st.markdown("---")
    st.subheader("금융 지식, AI와 함께 쉽고 재미있게!")
    st.write("먼저 간단한 레벨 테스트를 통해 당신의 금융 지식 수준을 확인하고, 맞춤형 학습 계획을 설계해 보세요.")
    if st.button("레벨 테스트 시작하기", type="primary", use_container_width=True):
        st.session_state.lt_current_q, st.session_state.lt_score, st.session_state.lt_user_answers = 0, 0, []
        st.session_state.current_page = 'level_test'
        st.rerun()

# 2. 레벨 테스트 페이지
def render_level_test_page():
    level_test_data = load_json_data('data/level_test_questions.json')
    if not level_test_data: st.error("레벨 테스트 문제 파일을 찾을 수 없습니다."); return
    
    total_q, q_index = len(level_test_data), st.session_state.lt_current_q
    st.title("금융 지식 레벨 테스트")
    st.progress(q_index / total_q, text=f"진행률: {q_index}/{total_q}")
    
    question_data = level_test_data[q_index]
    st.subheader(f"Q{q_index + 1}. {question_data['question']}")
    
    with st.form(key=f"lt_form_{q_index}"):
        user_answer = st.radio("답:", question_data["options"], index=None)
        if st.form_submit_button("제출", use_container_width=True):
            if user_answer:
                is_correct = (user_answer == question_data["answer"])
                if is_correct: st.session_state.lt_score += 1
                st.session_state.lt_user_answers.append({"q": question_data["question"], "sel": user_answer, "ans": question_data["answer"], "correct": is_correct})
                
                if q_index < total_q - 1: st.session_state.lt_current_q += 1
                else: st.session_state.current_page = 'result'
                st.rerun()
            else: st.warning("답을 선택해주세요!")

# 3. 레벨 테스트 결과 페이지
def render_result_page():
    score, total_q = st.session_state.lt_score, len(load_json_data('data/level_test_questions.json'))
    percentage = (score / total_q) * 100
    
    st.title("레벨 테스트 결과")

    display_level_name, folder_level_name = "", ""
    if percentage >= 80: display_level_name, folder_level_name = "고급자", "advanced"
    elif percentage >= 50: display_level_name, folder_level_name = "중급자", "intermediate"
    else: display_level_name, folder_level_name = "초급자", "beginner"
    
    st.session_state.level = folder_level_name
    if display_level_name == "고급자": st.balloons()
    
    st.subheader(f"당신의 금융 레벨은 **'{display_level_name}'** 입니다.")
    st.progress(percentage / 100, text=f"정답률: {percentage:.1f}% ({score}/{total_q})")
    
    with st.expander("오답 노트 확인하기"):
        incorrects = [ans for ans in st.session_state.lt_user_answers if not ans['correct']]
        if not incorrects: st.success("모든 문제를 맞혔습니다! 🥳")
        else:
            for ans in incorrects:
                st.error(f"Q. {ans['q']}\n\n- 나의 답: {ans['sel']}\n- 정답: {ans['ans']}")
    
    if st.button("나의 맞춤 학습 시작하기", type="primary", use_container_width=True):
        st.session_state.current_page = 'learning'
        st.rerun()

# 4. 학습 페이지 (챗봇 포함)
def render_learning_page():
    level, week, day = st.session_state.level, st.session_state.current_week, st.session_state.current_day
    content_path = f"curriculum/{level}/w{week}d{day}_content.md"
    content = load_markdown_content(content_path)

    st.title(f"[{level.capitalize()}] {week}주차 {day}일차 학습")
    
    with st.container(height=300):
        st.markdown(content)
    st.markdown("---")

    st.subheader("무엇이든 물어보세요! AI 튜터 💬")
    for msg in st.session_state.chat_messages:
        with st.chat_message(msg["role"]): st.markdown(msg["content"])

    if prompt := st.chat_input("오늘 학습 내용에 대해 질문해보세요..."):
        st.session_state.chat_messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"): st.markdown(prompt)

        with st.chat_message("assistant"):
            with st.spinner("AI 튜터가 답변을 생각하고 있어요..."):
                system_prompt = f"당신은 대학생 금융 교육 전문가입니다. 아래 학습 내용을 기반으로만 답변해주세요. 관련 없는 질문에는 정중히 거절하세요.\n\n--- 학습 내용 ---\n{content}\n--------------------"
                try:
                    response = openai.chat.completions.create(model="gpt-4o", messages=[{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt}])
                    ai_response = response.choices[0].message.content
                except Exception as e: ai_response = f"죄송합니다, API 요청 중 오류가 발생했습니다: {e}"
                st.markdown(ai_response)
        st.session_state.chat_messages.append({"role": "assistant", "content": ai_response})

    st.markdown("---")
    if content != "학습 콘텐츠를 준비 중입니다.":
        if st.button("학습 완료! 퀴즈 풀기", type="primary", use_container_width=True):
            st.session_state.dq_current_q, st.session_state.dq_score = 0, 0
            st.session_state.current_page = 'daily_quiz'
            st.rerun()

# 5. 일일 퀴즈 페이지
def render_daily_quiz_page():
    level, week, day = st.session_state.level, st.session_state.current_week, st.session_state.current_day
    quiz_data = load_json_data(f"curriculum/{level}/w{week}d{day}_quiz.json")

    st.title(f"[{level.capitalize()}] {week}주차 {day}일차 복습 퀴즈 📝")
    if not quiz_data: st.error("퀴즈 데이터를 찾을 수 없습니다."); return

    total_q, q_index = len(quiz_data), st.session_state.dq_current_q
    st.session_state.dq_total_q = total_q # 결과 페이지에서 사용하기 위해 저장

    st.progress(q_index / total_q, text=f"퀴즈 진행률: {q_index}/{total_q}")
    q_data = quiz_data[q_index]
    st.subheader(f"Q{q_index + 1}. {q_data['question']}")
    
    with st.form(key=f"dq_form_{q_index}"):
        user_answer = st.radio("답:", q_data["options"], index=None)
        if st.form_submit_button("제출", use_container_width=True):
            if user_answer:
                is_correct = (user_answer == q_data["answer"])
                if is_correct: st.session_state.dq_score += 1
                else: 
                    if q_data not in st.session_state.all_incorrect_answers:
                        st.session_state.all_incorrect_answers.append(q_data)
                
                if q_index < total_q - 1: st.session_state.dq_current_q += 1
                else: st.session_state.current_page = 'quiz_result' # ★★★ 결과 페이지로 이동 ★★★
                st.rerun()
            else: st.warning("답을 선택해주세요!")

# ★★★ 신규 추가 ★★★ 6. 일일 퀴즈 '결과' 페이지
def render_quiz_result_page():
    week, day = st.session_state.current_week, st.session_state.current_day
    
    st.title(f"{week}주차 {day}일차 학습 완료! 🎉")
    st.success("오늘의 학습과 퀴즈를 모두 마쳤습니다.")
    st.metric(label="퀴즈 결과", value=f"{st.session_state.dq_score} / {st.session_state.dq_total_q} 점")
    st.markdown("---")

    is_last_day = (week == 4 and day == 5)
    if is_last_day:
        if st.button("4주 완성! 최종 복습 하러가기", type="primary", use_container_width=True):
            st.session_state.current_page = 'final_review'
            st.rerun()
    else:
        if st.button("다음 차시 학습하기", type="primary", use_container_width=True):
            if st.session_state.current_day < 5: st.session_state.current_day += 1
            elif st.session_state.current_week < 4:
                st.session_state.current_week += 1
                st.session_state.current_day = 1
            
            st.session_state.chat_messages = []
            st.session_state.current_page = 'learning'
            st.rerun()

# 7. 최종 복습 페이지
def render_final_review_page():
    st.title("총정리: 오답 다시 풀기 🧠")
    st.write("4주간의 학습 중 틀렸던 모든 문제들을 다시 풀어보는 최종 복습 시간입니다.")
    st.markdown("---")
    
    incorrect_qs = st.session_state.all_incorrect_answers
    if not incorrect_qs:
        st.success("대단합니다! 4주간의 퀴즈에서 틀린 문제가 하나도 없어요. 🏆")
        st.balloons()
    else:
        for i, q_data in enumerate(incorrect_qs):
            st.subheader(f"오답 {i + 1}. {q_data['question']}")
            st.info(f"정답: **{q_data['answer']}**")
            st.markdown("---")
            
    if st.button("모든 과정 초기화하고 처음으로 돌아가기", use_container_width=True):
        for key in list(st.session_state.keys()): del st.session_state[key]
        st.rerun()

# --- 3. 메인 로직 ---

def main():
    initialize_session_state()
    
    pages = {
        'home': render_home_page, 'level_test': render_level_test_page,
        'result': render_result_page, 'learning': render_learning_page,
        'daily_quiz': render_daily_quiz_page,
        'quiz_result': render_quiz_result_page, # ★★★ 신규 페이지 추가
        'final_review': render_final_review_page
    }
    
    page_to_render = pages.get(st.session_state.current_page, render_home_page)
    page_to_render()

if __name__ == "__main__":
    main()