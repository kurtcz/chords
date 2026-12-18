using Chords.Services;

namespace Chords;

public class App : Application
{
    private readonly AppState state;
    private readonly RatePrompt ratePrompt;

    public App(AppState state, RatePrompt ratePrompt)
    {
        this.state = state;
        this.ratePrompt = ratePrompt;
        state.Attach(this);
    }

    protected override Window CreateWindow(IActivationState activationState)
    {
        var window = new Window(new MainPage(state)) { Title = "Chord Expert" };
        // A phone may keep the app running for days: count each day it comes back and ask to rate when due.
        window.Resumed += (_, _) => ratePrompt.OnResumed();
        return window;
    }
}
