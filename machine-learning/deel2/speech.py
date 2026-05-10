import speech_recognition as sr

def luister() -> str:
    #neemt audio op via mic en zet om naar tekst
    #returnt transcript als string

    recognizer = sr.Recognizer()

    with sr.Microphone() as source:
        print("Spreek nu ...")
        recognizer.adjust_for_ambient_noise(source, duration= 1)
        audio = recognizer.listen(source, timeout=10, phrase_time_limit=20) #20 sec luisteren normaal, hoelang wacht voor geluid (timeout)

    try:
        transcript = recognizer.recognize_google(audio, language="nl-NL")
        print(f"Transcript: {transcript}")
        return transcript
    except sr.UnknownValueError:
        return "Ik kon je niet verstaan, probeer opnieuw"
    except sr.RequestError:
        return "Spraakservice niet beschikbaar"
    
if __name__ == "__main__":
    tekst = luister()
    print(f"Resultaat:{tekst}")