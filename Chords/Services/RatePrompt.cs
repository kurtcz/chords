using Chords.Models;

namespace Chords.Services;

/// <summary>
/// When to ask the user to rate the app in the store: once the app has been used for a while, and again only
/// when the user asked to be reminded later. Rating the app or declining ends the asking for good.
/// </summary>
public class RatePrompt
{
    /// <summary>The app's page in Google Play.</summary>
    public const string PlayStoreUrl = "https://play.google.com/store/apps/details?id=com.tnemec.chords.android";
    /// <summary>The app's page in the App Store (app id 6832216331), opening the review sheet.</summary>
    public const string AppStoreUrl = "https://apps.apple.com/app/id6832216331?action=write-review";
    /// <summary>The store page of the current platform.</summary>
    public static string StoreUrl => OperatingSystem.IsIOS() ? AppStoreUrl : PlayStoreUrl;

    /// <summary>Days of use before the first ask, so the user knows the app.</summary>
    private const int MinUseDays = 5;
    /// <summary>Time from the first use (with this feature) to the first ask.</summary>
    private static readonly TimeSpan FirstDelay = TimeSpan.FromDays(7);
    /// <summary>Time "Remind me later" waits.</summary>
    private static readonly TimeSpan RemindDelay = TimeSpan.FromDays(14);
    /// <summary>
    /// Days of use "Remind me later" also waits for (today not counted), so a user who comes back after a long
    /// break uses the app again for a while before being asked.
    /// </summary>
    private const int RemindUseDays = 3;

    private readonly SettingsModel settings;
    private bool shown;

    public RatePrompt(AppState state)
    {
        settings = state.Settings;
        if (settings.RatePromptDone)
        {
            return;
        }
        settings.RatePromptAfter ??= DateTime.UtcNow + FirstDelay;
        CountDay();
    }

    /// <summary>
    /// Counts today as a day of use, once. Called when the app starts and when it comes back to the foreground,
    /// since a phone may keep the app running for days.
    /// </summary>
    public void CountDay()
    {
        if (settings.RatePromptDone || settings.LastUseDay == DateTime.Today)
        {
            return;
        }
        settings.LastUseDay = DateTime.Today;
        settings.UseDays++;
        settings.Save();
    }

    /// <summary>The app came back to the foreground (after <see cref="CountDay"/>); the prompt may be due now.</summary>
    public event Action Resumed;

    public void OnResumed()
    {
        CountDay();
        Resumed?.Invoke();
    }

    /// <summary>The prompt should show now: it is time and it is not already waiting for an answer.</summary>
    public bool IsDue => !shown
                         && !settings.RatePromptDone
                         && settings.UseDays >= (settings.RatePromptUseDays ?? MinUseDays)
                         && DateTime.UtcNow >= settings.RatePromptAfter;

    /// <summary>
    /// The prompt is on screen. Left unanswered (the page rebuilt on a language switch), it shows again only
    /// after the app starts anew.
    /// </summary>
    public void Shown() => shown = true;

    /// <summary>The user agreed to rate: open the store page and never ask again.</summary>
    public async Task RateAsync()
    {
        Finish();
        try
        {
            await Launcher.Default.OpenAsync(new Uri(StoreUrl));
        }
        catch (Exception e)
        {
            System.Diagnostics.Debug.WriteLine($"Cannot open the store\n{e.Message}");
        }
    }

    /// <summary>Ask again at the earliest in two weeks, and after three more days of use.</summary>
    public void RemindLater()
    {
        shown = false;
        settings.RatePromptAfter = DateTime.UtcNow + RemindDelay;
        // Today is already counted (CountDay runs on every start and resume).
        settings.RatePromptUseDays = settings.UseDays + RemindUseDays;
        settings.Save();
    }

    /// <summary>The user declined or already went to the store: never ask again.</summary>
    public void Finish()
    {
        if (settings.RatePromptDone)
        {
            return;
        }
        settings.RatePromptDone = true;
        settings.Save();
    }
}
