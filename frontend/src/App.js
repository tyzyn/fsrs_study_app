import React, { useState, useEffect } from 'react';
import './App.css';

function App() {
  // Session state
  const [session, setSession] = useState(null);
  const [sessionQuestions, setSessionQuestions] = useState([]);
  const [currentQuestionIndex, setCurrentQuestionIndex] = useState(0);
  const [sessionStats, setSessionStats] = useState(null);
  
  // Question state
  const [selectedAnswer, setSelectedAnswer] = useState('');
  const [showResult, setShowResult] = useState(false);
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [startTime, setStartTime] = useState(null);
  const [showDifficultySelection, setShowDifficultySelection] = useState(false);
  const [selectedDifficulty, setSelectedDifficulty] = useState(null);
  const [processingDifficulty, setProcessingDifficulty] = useState(false);

  const startStudySession = async (sessionSize = 10) => {
    setLoading(true);
    try {
      const response = await fetch('http://localhost:8000/session/start', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({ session_size: sessionSize })
      });
      const data = await response.json();
      
      if (data.session_id) {
        setSession(data);
        setSessionQuestions(data.cards);
        setCurrentQuestionIndex(0);
        setSelectedAnswer('');
        setShowResult(false);
        setResult(null);
        setSessionStats(null);
        setShowDifficultySelection(false);
        setSelectedDifficulty(null);
        setProcessingDifficulty(false);
        setStartTime(Date.now());
      }
    } catch (error) {
      console.error('Error starting session:', error);
    }
    setLoading(false);
  };

  const handleAnswerSelect = (answer) => {
    setSelectedAnswer(answer);
  };

  const submitAnswer = async (fsrsRating = null) => {
    if (!selectedAnswer || !session || !getCurrentQuestion()) return;

    const duration = startTime ? Date.now() - startTime : 0;
    setLoading(true);
    
    try {
      const response = await fetch(`http://localhost:8000/session/${session.session_id}/answer`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          card_id: getCurrentQuestion().id,
          session_id: session.session_id,
          selected_answer: selectedAnswer,
          duration_ms: duration,
          fsrs_rating: fsrsRating
        })
      });
      const data = await response.json();
      setResult(data);
      
      // If the answer was correct but no difficulty was provided, show difficulty selection
      if (data.needs_difficulty_rating) {
        setShowDifficultySelection(true);
      } else if (fsrsRating !== null) {
        // If we just submitted with a difficulty rating, don't show result - we'll auto-advance
        setShowResult(false);
        setShowDifficultySelection(false);
      } else {
        setShowResult(true);
        setShowDifficultySelection(false);
      }
    } catch (error) {
      console.error('Error submitting answer:', error);
    }
    setLoading(false);
  };

  const handleDifficultySelect = async (rating) => {
    setSelectedDifficulty(rating);
    setProcessingDifficulty(true);
    
    // Re-submit with the difficulty rating
    await submitAnswer(rating);
    
    // Automatically move to next question after a brief delay
    setTimeout(() => {
      setProcessingDifficulty(false);
      nextQuestion();
    }, 1500); // 1.5 second delay to process
  };

  const nextQuestion = () => {
    // Add a brief processing state for consistency
    setProcessingDifficulty(true);
    
    setTimeout(() => {
      if (currentQuestionIndex < sessionQuestions.length - 1) {
        setCurrentQuestionIndex(currentQuestionIndex + 1);
        setSelectedAnswer('');
        setShowResult(false);
        setResult(null);
        setShowDifficultySelection(false);
        setSelectedDifficulty(null);
        setProcessingDifficulty(false);
        setStartTime(Date.now());
      } else {
        setProcessingDifficulty(false);
        endSession();
      }
    }, 800); // Shorter delay for wrong answers
  };

  const endSession = async () => {
    if (!session) return;
    
    setLoading(true);
    try {
      await fetch(`http://localhost:8000/session/${session.session_id}/end`, {
        method: 'POST'
      });
      
      // Get session stats
      const statsResponse = await fetch(`http://localhost:8000/session/${session.session_id}/stats`);
      const stats = await statsResponse.json();
      setSessionStats(stats);
    } catch (error) {
      console.error('Error ending session:', error);
    }
    setLoading(false);
  };

  const getCurrentQuestion = () => {
    return sessionQuestions[currentQuestionIndex] || null;
  };

  const isLastQuestion = () => {
    return currentQuestionIndex >= sessionQuestions.length - 1;
  };

  useEffect(() => {
    startStudySession();
  }, []);

  const getChoiceClass = (choice) => {
    if (!showResult) {
      return selectedAnswer === choice ? 'choice selected' : 'choice';
    }
    
    if (choice === result?.correct_answer) {
      return 'choice correct';
    }
    if (choice === selectedAnswer && !result?.correct) {
      return 'choice incorrect';
    }
    return 'choice';
  };

  // Session complete view
  if (sessionStats) {
    return (
      <div className="App">
        <header className="App-header">
          <h1>FSRS Study App</h1>
        </header>
        
        <main className="main-content">
          <div className="session-complete">
            <h2>Session Complete! 🎉</h2>
            
            <div className="stats-grid">
              <div className="stat-item">
                <div className="stat-number">{sessionStats.total_questions}</div>
                <div className="stat-label">Questions</div>
              </div>
              <div className="stat-item">
                <div className="stat-number">{sessionStats.correct_answers}</div>
                <div className="stat-label">Correct</div>
              </div>
              <div className="stat-item">
                <div className="stat-number">{Math.round(sessionStats.accuracy * 100)}%</div>
                <div className="stat-label">Accuracy</div>
              </div>
              <div className="stat-item">
                <div className="stat-number">{Math.round(sessionStats.average_duration_ms / 1000)}s</div>
                <div className="stat-label">Avg Time</div>
              </div>
            </div>
            
            <button
              className="start-new-session-btn"
              onClick={() => startStudySession()}
              disabled={loading}
            >
              Start New Session
            </button>
          </div>
        </main>
      </div>
    );
  }

  const currentQuestion = getCurrentQuestion();

  return (
    <div className="App">
      <header className="App-header">
        <h1>FSRS Study App</h1>
        {session && (
          <div className="session-progress">
            Question {currentQuestionIndex + 1} of {sessionQuestions.length}
          </div>
        )}
      </header>
      
      <main className="main-content">
        {loading && <div className="loading">Loading...</div>}
        
        {processingDifficulty && (
          <div className="processing-difficulty">
            <div className="spinner"></div>
            <p>Processing your response...</p>
          </div>
        )}
        
        {currentQuestion && !loading && !processingDifficulty && (
          <div className="question-container">
            <div className="question-number">
              Question #{currentQuestion.number}
            </div>
            
            <div className="question-text">
              {currentQuestion.question}
            </div>
            
            <div className="choices">
              {['A', 'B', 'C', 'D'].map((choice) => (
                <div
                  key={choice}
                  className={getChoiceClass(choice)}
                  onClick={() => !showResult && handleAnswerSelect(choice)}
                >
                  <span className="choice-letter">{choice}.</span>
                  <span className="choice-text">
                    {currentQuestion[`choice_${choice.toLowerCase()}`]}
                  </span>
                </div>
              ))}
            </div>
            
            {!showResult && !showDifficultySelection && (
              <button
                className="submit-btn"
                onClick={() => submitAnswer()}
                disabled={!selectedAnswer || loading}
              >
                Submit Answer
              </button>
            )}
            
            {showDifficultySelection && result && result.correct && (
              <div className="difficulty-selection">
                <div className="result correct">
                  ✓ Correct!
                </div>
                
                <div className="correct-answer">
                  Correct Answer: {result.correct_answer}
                </div>
                
                {result.explanation && (
                  <div className="explanation">
                    <h4>Explanation:</h4>
                    <p>{result.explanation}</p>
                  </div>
                )}
                
                <div className="difficulty-prompt">
                  <h4>How difficult was this question for you?</h4>
                  <div className="difficulty-buttons">
                    <button
                      className={`difficulty-btn hard ${selectedDifficulty === 2 ? 'selected' : ''}`}
                      onClick={() => handleDifficultySelect(2)}
                      disabled={loading || selectedDifficulty !== null}
                    >
                      {selectedDifficulty === 2 ? '✓ Hard (2)' : 'Hard (2)'}
                    </button>
                    <button
                      className={`difficulty-btn good ${selectedDifficulty === 3 ? 'selected' : ''}`}
                      onClick={() => handleDifficultySelect(3)}
                      disabled={loading || selectedDifficulty !== null}
                    >
                      {selectedDifficulty === 3 ? '✓ Good (3)' : 'Good (3)'}
                    </button>
                    <button
                      className={`difficulty-btn easy ${selectedDifficulty === 4 ? 'selected' : ''}`}
                      onClick={() => handleDifficultySelect(4)}
                      disabled={loading || selectedDifficulty !== null}
                    >
                      {selectedDifficulty === 4 ? '✓ Easy (4)' : 'Easy (4)'}
                    </button>
                  </div>
                </div>
              </div>
            )}

            {showResult && result && (
              <div className="result-container">
                <div className={`result ${result.correct ? 'correct' : 'incorrect'}`}>
                  {result.correct ? '✓ Correct!' : '✗ Incorrect'}
                </div>
                
                <div className="correct-answer">
                  Correct Answer: {result.correct_answer}
                </div>
                
                {result.explanation && (
                  <div className="explanation">
                    <h4>Explanation:</h4>
                    <p>{result.explanation}</p>
                  </div>
                )}
                
                <div className="next-due">
                  Next review: {new Date(result.next_due).toLocaleDateString()}
                </div>
                
                <button
                  className="next-btn"
                  onClick={nextQuestion}
                  disabled={loading}
                >
                  {isLastQuestion() ? 'Complete Session' : 'Next Question'}
                </button>
              </div>
            )}
          </div>
        )}
        
        {!session && !loading && (
          <div className="no-session">
            <p>No active study session</p>
            <button onClick={() => startStudySession()}>Start Study Session</button>
          </div>
        )}
      </main>
    </div>
  );
}

export default App;
